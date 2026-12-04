import React, { useEffect, useState } from "react";
import { CheckCircle2, Plus, Save, Sliders } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { api, extractErrorMessage } from "../services/api";
import type { DefectCategory, SeverityThresholdConfig } from "../types";

export const SettingsPage: React.FC = () => {
  const { user, refreshUser } = useAuth();
  const isAdmin = user?.role_code === "ADMIN";
  const canEditThresholds = isAdmin || user?.role_code === "PRODUCTION_MANAGER";

  const [profile, setProfile] = useState({
    full_name: user?.full_name || "",
    department: user?.department || "",
    phone: user?.phone || "",
  });
  const [passwords, setPasswords] = useState({
    current_password: "",
    new_password: "",
  });
  const [thresholds, setThresholds] = useState<SeverityThresholdConfig | null>(null);
  const [categories, setCategories] = useState<DefectCategory[]>([]);
  const [newCat, setNewCat] = useState({
    name: "",
    description: "",
    color_hex: "#EA580C",
    severity_weight: 1.0,
  });
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    api.get<SeverityThresholdConfig>("/inspections/severity-config/").then((r) => setThresholds(r.data));
    api.get<DefectCategory[]>("/detection/categories/").then((r) => setCategories(r.data));
  }, []);

  const showToast = (msg: string) => {
    setError("");
    setMessage(msg);
    setTimeout(() => setMessage(""), 3500);
  };

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.patch("/auth/me/", profile);
      await refreshUser();
      showToast("Profile updated successfully.");
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/auth/change-password/", passwords);
      setPasswords({ current_password: "", new_password: "" });
      showToast("Password changed successfully.");
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleSaveThresholds = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!thresholds) return;
    try {
      const res = await api.put<SeverityThresholdConfig>("/inspections/severity-config/", thresholds);
      setThresholds(res.data);
      showToast("Severity thresholds saved.");
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleAddCategory = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/detection/categories/", newCat);
      setNewCat({ name: "", description: "", color_hex: "#EA580C", severity_weight: 1.0 });
      const r = await api.get<DefectCategory[]>("/detection/categories/");
      setCategories(r.data);
      showToast("Defect category added.");
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold text-zinc-900">
          Platform & Quality Settings
        </h1>
        <p className="text-sm text-zinc-500 mt-0.5">
          Configure account security, severity decision thresholds, and supported defect classes.
        </p>
      </div>

      {message && (
        <div className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-xs font-semibold text-emerald-700 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4" /> {message}
        </div>
      )}
      {error && (
        <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-xs font-semibold text-rose-700">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Profile */}
        <form onSubmit={handleSaveProfile} className="rounded-2xl bg-white border border-stone-200 p-6 space-y-4">
          <h2 className="font-display font-bold text-zinc-900 text-base">Account Profile</h2>
          <div>
            <label className="block text-xs font-semibold text-zinc-700 mb-1">Full Name</label>
            <input
              type="text"
              value={profile.full_name}
              onChange={(e) => setProfile({ ...profile, full_name: e.target.value })}
              className="w-full px-3 py-2 rounded-xl border border-stone-300 text-sm"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">Department</label>
              <input
                type="text"
                value={profile.department}
                onChange={(e) => setProfile({ ...profile, department: e.target.value })}
                className="w-full px-3 py-2 rounded-xl border border-stone-300 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">Phone</label>
              <input
                type="text"
                value={profile.phone}
                onChange={(e) => setProfile({ ...profile, phone: e.target.value })}
                className="w-full px-3 py-2 rounded-xl border border-stone-300 text-sm"
              />
            </div>
          </div>
          <button
            type="submit"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-zinc-900 text-white text-xs font-semibold"
          >
            <Save className="w-3.5 h-3.5" /> Save Profile
          </button>
        </form>

        {/* Password */}
        <form onSubmit={handleChangePassword} className="rounded-2xl bg-white border border-stone-200 p-6 space-y-4">
          <h2 className="font-display font-bold text-zinc-900 text-base">Password Security</h2>
          <div>
            <label className="block text-xs font-semibold text-zinc-700 mb-1">Current Password</label>
            <input
              type="password"
              required
              value={passwords.current_password}
              onChange={(e) => setPasswords({ ...passwords, current_password: e.target.value })}
              className="w-full px-3 py-2 rounded-xl border border-stone-300 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-zinc-700 mb-1">New Password</label>
            <input
              type="password"
              required
              minLength={8}
              value={passwords.new_password}
              onChange={(e) => setPasswords({ ...passwords, new_password: e.target.value })}
              className="w-full px-3 py-2 rounded-xl border border-stone-300 text-sm"
            />
          </div>
          <button
            type="submit"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-orange-600 text-white text-xs font-semibold"
          >
            Update Password
          </button>
        </form>
      </div>

      {/* Configurable Severity Thresholds */}
      {thresholds && (
        <form onSubmit={handleSaveThresholds} className="rounded-2xl bg-white border border-stone-200 p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="font-display font-bold text-zinc-900 text-base flex items-center gap-2">
                <Sliders className="w-4 h-4 text-orange-600" /> Configurable Severity & Quality Thresholds
              </h2>
              <p className="text-xs text-zinc-500">
                Adjust area %, defect count, and severity score boundaries for PASS / WARNING / FAIL grading.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">LOW Max Area (%)</label>
              <input
                type="number"
                step="0.1"
                disabled={!canEditThresholds}
                value={thresholds.low_max_area_pct}
                onChange={(e) => setThresholds({ ...thresholds, low_max_area_pct: Number(e.target.value) })}
                className="w-full px-3 py-2 rounded-xl border border-stone-300 text-sm font-mono-tech"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">MEDIUM Max Area (%)</label>
              <input
                type="number"
                step="0.1"
                disabled={!canEditThresholds}
                value={thresholds.medium_max_area_pct}
                onChange={(e) => setThresholds({ ...thresholds, medium_max_area_pct: Number(e.target.value) })}
                className="w-full px-3 py-2 rounded-xl border border-stone-300 text-sm font-mono-tech"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">PASS Max Score</label>
              <input
                type="number"
                step="0.01"
                disabled={!canEditThresholds}
                value={thresholds.pass_max_severity_score}
                onChange={(e) => setThresholds({ ...thresholds, pass_max_severity_score: Number(e.target.value) })}
                className="w-full px-3 py-2 rounded-xl border border-stone-300 text-sm font-mono-tech"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">WARNING Max Score</label>
              <input
                type="number"
                step="0.01"
                disabled={!canEditThresholds}
                value={thresholds.warning_max_severity_score}
                onChange={(e) => setThresholds({ ...thresholds, warning_max_severity_score: Number(e.target.value) })}
                className="w-full px-3 py-2 rounded-xl border border-stone-300 text-sm font-mono-tech"
              />
            </div>
          </div>

          {canEditThresholds && (
            <button
              type="submit"
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-semibold"
            >
              <Save className="w-3.5 h-3.5" /> Save Quality Rules
            </button>
          )}
        </form>
      )}

      {/* Defect Categories */}
      <div className="rounded-2xl bg-white border border-stone-200 p-6 space-y-4">
        <h2 className="font-display font-bold text-zinc-900 text-base">
          Supported Defect Categories ({categories.length})
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {categories.map((c) => (
            <div key={c.id} className="p-3.5 rounded-xl border border-stone-200 bg-stone-50/70 flex items-start gap-3">
              <span className="w-3 h-3 rounded-full mt-1 shrink-0" style={{ backgroundColor: c.color_hex }} />
              <div>
                <div className="font-semibold text-xs text-zinc-900">{c.name}</div>
                <div className="text-[11px] text-zinc-500 mt-0.5">{c.description}</div>
                <div className="text-[10px] font-mono-tech text-zinc-400 mt-1">
                  Weight: {c.severity_weight}
                </div>
              </div>
            </div>
          ))}
        </div>

        {isAdmin && (
          <form onSubmit={handleAddCategory} className="pt-4 border-t border-stone-200 grid grid-cols-1 sm:grid-cols-4 gap-3">
            <input
              type="text"
              required
              placeholder="New category name"
              value={newCat.name}
              onChange={(e) => setNewCat({ ...newCat, name: e.target.value })}
              className="px-3 py-2 rounded-xl border border-stone-300 text-xs"
            />
            <input
              type="text"
              placeholder="Description"
              value={newCat.description}
              onChange={(e) => setNewCat({ ...newCat, description: e.target.value })}
              className="sm:col-span-2 px-3 py-2 rounded-xl border border-stone-300 text-xs"
            />
            <button
              type="submit"
              className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl bg-zinc-900 text-white text-xs font-semibold"
            >
              <Plus className="w-3.5 h-3.5" /> Add Category
            </button>
          </form>
        )}
      </div>
    </div>
  );
};
