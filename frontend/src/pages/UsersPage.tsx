import React, { useCallback, useEffect, useState } from "react";
import { Activity, Download, UserPlus } from "lucide-react";
import { api, extractErrorMessage } from "../services/api";
import type { PaginatedResponse, UserActivityItem, UserProfile } from "../types";

export const UsersPage: React.FC = () => {
  const [users, setUsers] = useState<UserProfile[]>([]);
  const [activities, setActivities] = useState<UserActivityItem[]>([]);
  const [showCreate, setShowCreate] = useState(false);
  const [error, setError] = useState("");
  const [form, setForm] = useState({
    username: "",
    email: "",
    full_name: "",
    role_code: "QUALITY_INSPECTOR",
    department: "Loom Floor QA",
    password: "",
  });

  const loadData = useCallback(async () => {
    const [uRes, aRes] = await Promise.all([
      api.get<PaginatedResponse<UserProfile>>("/users/"),
      api.get<PaginatedResponse<UserActivityItem>>("/users/activity/"),
    ]);
    setUsers(uRes.data.results);
    setActivities(aRes.data.results);
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("/users/", form);
      setShowCreate(false);
      setForm({
        username: "",
        email: "",
        full_name: "",
        role_code: "QUALITY_INSPECTOR",
        department: "Loom Floor QA",
        password: "",
      });
      loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleRoleChange = async (userId: number, role_code: string) => {
    await api.post(`/users/${userId}/assign-role/`, { role_code });
    loadData();
  };

  const handleToggleActive = async (u: UserProfile) => {
    await api.patch(`/users/${u.id}/`, { is_active: !u.is_active });
    loadData();
  };

  const handleExportAuditCSV = async () => {
    const res = await api.get("/users/activity/export/", { responseType: "blob" });
    const url = URL.createObjectURL(res.data);
    const a = document.createElement("a");
    a.href = url;
    a.download = "texvision_audit_log.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold text-zinc-900">
            User & Role Management
          </h1>
          <p className="text-sm text-zinc-500 mt-0.5">
            Assign RBAC permissions and monitor platform audit activity.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowCreate((v) => !v)}
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-orange-600 hover:bg-orange-700 text-white text-xs font-semibold"
        >
          <UserPlus className="w-4 h-4" /> Add Platform User
        </button>
      </div>

      {error && (
        <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-700">
          {error}
        </div>
      )}

      {showCreate && (
        <form
          onSubmit={handleCreate}
          className="rounded-2xl bg-white border border-stone-200 p-5 grid grid-cols-1 sm:grid-cols-3 gap-4"
        >
          <input
            type="text"
            required
            placeholder="Username"
            value={form.username}
            onChange={(e) => setForm({ ...form, username: e.target.value })}
            className="px-3 py-2 rounded-xl border border-stone-300 text-sm"
          />
          <input
            type="email"
            required
            placeholder="Email"
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
            className="px-3 py-2 rounded-xl border border-stone-300 text-sm"
          />
          <input
            type="text"
            required
            placeholder="Full Name"
            value={form.full_name}
            onChange={(e) => setForm({ ...form, full_name: e.target.value })}
            className="px-3 py-2 rounded-xl border border-stone-300 text-sm"
          />
          <select
            value={form.role_code}
            onChange={(e) => setForm({ ...form, role_code: e.target.value })}
            className="px-3 py-2 rounded-xl border border-stone-300 text-sm bg-white"
          >
            <option value="ADMIN">Administrator</option>
            <option value="QUALITY_INSPECTOR">Quality Inspector</option>
            <option value="PRODUCTION_MANAGER">Production Manager</option>
          </select>
          <input
            type="password"
            required
            minLength={8}
            placeholder="Password (min 8 chars)"
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
            className="px-3 py-2 rounded-xl border border-stone-300 text-sm"
          />
          <button
            type="submit"
            className="px-4 py-2 rounded-xl bg-zinc-900 text-white text-xs font-semibold"
          >
            Create User
          </button>
        </form>
      )}

      {/* Users Table */}
      <div className="rounded-2xl bg-white border border-stone-200 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-stone-50 text-xs font-semibold uppercase text-zinc-500 border-b border-stone-200">
              <tr>
                <th className="px-5 py-3">User</th>
                <th className="px-5 py-3">Email</th>
                <th className="px-5 py-3">Department</th>
                <th className="px-5 py-3">Role</th>
                <th className="px-5 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100">
              {users.map((u) => (
                <tr key={u.id}>
                  <td className="px-5 py-3">
                    <div className="font-semibold text-zinc-900">{u.full_name || u.username}</div>
                    <div className="text-xs text-zinc-500 font-mono-tech">@{u.username}</div>
                  </td>
                  <td className="px-5 py-3 text-xs text-zinc-600">{u.email}</td>
                  <td className="px-5 py-3 text-xs text-zinc-600">{u.department}</td>
                  <td className="px-5 py-3">
                    <select
                      value={u.role_code}
                      onChange={(e) => handleRoleChange(u.id, e.target.value)}
                      className="px-2.5 py-1.5 rounded-lg border border-stone-300 text-xs bg-white font-medium"
                    >
                      <option value="ADMIN">ADMIN</option>
                      <option value="QUALITY_INSPECTOR">QUALITY INSPECTOR</option>
                      <option value="PRODUCTION_MANAGER">PRODUCTION MANAGER</option>
                    </select>
                  </td>
                  <td className="px-5 py-3">
                    <button
                      type="button"
                      onClick={() => handleToggleActive(u)}
                      className={`px-2.5 py-1 rounded-full text-xs font-semibold border ${
                        u.is_active
                          ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                          : "bg-stone-100 text-stone-500 border-stone-200"
                      }`}
                    >
                      {u.is_active ? "Active" : "Disabled"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Audit Log */}
      <div className="rounded-2xl bg-white border border-stone-200 p-5">
        <div className="flex items-center justify-between gap-2 mb-4">
          <h2 className="font-display font-bold text-zinc-900 text-base flex items-center gap-2">
            <Activity className="w-4 h-4 text-orange-600" /> Recent User Activity Log
          </h2>
          <button
            type="button"
            onClick={handleExportAuditCSV}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-stone-300 bg-stone-50 hover:bg-orange-50 text-xs font-semibold text-zinc-700 transition"
          >
            <Download className="w-3.5 h-3.5" /> Export Audit CSV
          </button>
        </div>
        <div className="space-y-2.5 max-h-80 overflow-y-auto">
          {activities.map((a) => (
            <div
              key={a.id}
              className="flex flex-wrap items-center justify-between gap-2 p-3 rounded-xl bg-stone-50 border border-stone-200/70 text-xs"
            >
              <div>
                <span className="font-semibold text-zinc-900">{a.username}</span>{" "}
                <span className="px-2 py-0.5 rounded bg-orange-50 text-orange-700 font-mono-tech font-medium mx-1">
                  {a.action}
                </span>
                <span className="text-zinc-500">
                  {a.resource_type} {a.resource_id ? `#${a.resource_id}` : ""}
                </span>
              </div>
              <span className="text-zinc-400 font-mono-tech">
                {new Date(a.created_at).toLocaleString()}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
