import React, { useCallback, useEffect, useState } from "react";
import { Database, FolderPlus, GitBranch, ImagePlus, Split } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useAuth } from "../context/AuthContext";
import { api, extractErrorMessage } from "../services/api";
import type { DefectCategory, FabricDatasetItem, PaginatedResponse } from "../types";

export const DatasetsPage: React.FC = () => {
  const { user } = useAuth();
  const isAdmin = user?.role_code === "ADMIN";
  const [datasets, setDatasets] = useState<FabricDatasetItem[]>([]);
  const [selected, setSelected] = useState<FabricDatasetItem | null>(null);
  const [categories, setCategories] = useState<DefectCategory[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  // Create dataset modal/panel state
  const [showCreate, setShowCreate] = useState(false);
  const [newName, setNewName] = useState("");
  const [newVersion, setNewVersion] = useState("v1.0");
  const [newSource, setNewSource] = useState("CUSTOM");
  const [newDesc, setNewDesc] = useState("");
  const [zipFile, setZipFile] = useState<File | null>(null);

  // Upload images to selected dataset
  const [uploadCat, setUploadCat] = useState("Broken Yarn");
  const [uploadFiles, setUploadFiles] = useState<FileList | null>(null);

  const loadDatasets = useCallback(async () => {
    const res = await api.get<PaginatedResponse<FabricDatasetItem>>("/datasets/");
    setDatasets(res.data.results);
    if (res.data.results.length > 0 && !selected) {
      const detail = await api.get<FabricDatasetItem>(`/datasets/${res.data.results[0].id}/`);
      setSelected(detail.data);
    }
  }, [selected]);

  useEffect(() => {
    loadDatasets();
    api.get<DefectCategory[]>("/detection/categories/").then((r) => setCategories(r.data)).catch(() => {});
  }, [loadDatasets]);

  const selectDataset = async (id: number) => {
    const res = await api.get<FabricDatasetItem>(`/datasets/${id}/`);
    setSelected(res.data);
  };

  const handleCreateDataset = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const fd = new FormData();
      fd.append("name", newName);
      fd.append("version", newVersion);
      fd.append("source_type", newSource);
      fd.append("description", newDesc);
      if (zipFile) fd.append("archive", zipFile);
      const res = await api.post<FabricDatasetItem>("/datasets/", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setShowCreate(false);
      setNewName("");
      setZipFile(null);
      await loadDatasets();
      setSelected(res.data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleUploadImages = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || !uploadFiles || uploadFiles.length === 0) return;
    setBusy(true);
    setError("");
    try {
      const fd = new FormData();
      fd.append("category_name", uploadCat);
      Array.from(uploadFiles).forEach((f) => fd.append("images", f));
      const res = await api.post<FabricDatasetItem>(
        `/datasets/${selected.id}/upload-images/`,
        fd,
        { headers: { "Content-Type": "multipart/form-data" } }
      );
      setSelected(res.data);
      setUploadFiles(null);
      await loadDatasets();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleResplit = async () => {
    if (!selected) return;
    setBusy(true);
    try {
      const res = await api.post<FabricDatasetItem>(`/datasets/${selected.id}/split/`, {
        train_ratio: 0.7,
        val_ratio: 0.15,
        test_ratio: 0.15,
        seed: 42,
      });
      setSelected(res.data);
      await loadDatasets();
    } finally {
      setBusy(false);
    }
  };

  const classChartData = selected
    ? Object.entries(selected.class_distribution || {}).map(([name, count]) => ({ name, count }))
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold text-zinc-900">
            Dataset Administration
          </h1>
          <p className="text-sm text-zinc-500 mt-0.5">
            Manage AITEX, TILDA, and custom textile datasets with duplicate hashing and stratified splitting.
          </p>
        </div>

        {isAdmin && (
          <button
            type="button"
            onClick={() => setShowCreate((v) => !v)}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-orange-600 hover:bg-orange-700 text-white text-xs font-semibold shadow-xs transition"
          >
            <FolderPlus className="w-4 h-4" /> New Dataset Version
          </button>
        )}
      </div>

      {error && (
        <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-xs font-medium text-rose-700">
          {error}
        </div>
      )}

      {showCreate && isAdmin && (
        <form
          onSubmit={handleCreateDataset}
          className="rounded-2xl bg-white border border-stone-200 p-6 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4"
        >
          <input
            type="text"
            required
            placeholder="Dataset Name"
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            className="px-3 py-2 rounded-xl border border-stone-300 text-sm"
          />
          <input
            type="text"
            required
            placeholder="Version (e.g. v1.1)"
            value={newVersion}
            onChange={(e) => setNewVersion(e.target.value)}
            className="px-3 py-2 rounded-xl border border-stone-300 text-sm"
          />
          <select
            value={newSource}
            onChange={(e) => setNewSource(e.target.value)}
            className="px-3 py-2 rounded-xl border border-stone-300 text-sm bg-white"
          >
            <option value="CUSTOM">Custom Dataset</option>
            <option value="AITEX">AITEX Adapter</option>
            <option value="TILDA">TILDA Adapter</option>
            <option value="GENERIC">Generic Class Folders</option>
          </select>
          <input
            type="file"
            accept=".zip"
            onChange={(e) => setZipFile(e.target.files?.[0] || null)}
            className="text-xs text-zinc-600 file:mr-2 file:py-2 file:px-3 file:rounded-lg file:border-0 file:bg-stone-100 file:font-semibold"
          />
          <input
            type="text"
            placeholder="Description / license notes"
            value={newDesc}
            onChange={(e) => setNewDesc(e.target.value)}
            className="sm:col-span-3 px-3 py-2 rounded-xl border border-stone-300 text-sm"
          />
          <button
            type="submit"
            disabled={busy}
            className="px-4 py-2 rounded-xl bg-zinc-900 text-white text-xs font-semibold hover:bg-zinc-800"
          >
            {busy ? "Ingesting..." : "Create & Ingest"}
          </button>
        </form>
      )}

      {/* Dataset Selector Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {datasets.map((ds) => (
          <button
            key={ds.id}
            type="button"
            onClick={() => selectDataset(ds.id)}
            className={`text-left rounded-2xl p-5 border transition ${
              selected?.id === ds.id
                ? "bg-white border-orange-500 ring-2 ring-orange-500/15 shadow-sm"
                : "bg-white border-stone-200 hover:border-stone-300"
            }`}
          >
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-orange-600">
                <Database className="w-3.5 h-3.5" /> {ds.source_type}
              </span>
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-stone-100 text-zinc-700 font-mono-tech text-[11px]">
                <GitBranch className="w-3 h-3" /> {ds.version}
              </span>
            </div>
            <h3 className="font-display font-bold text-zinc-900 mt-2">{ds.name}</h3>
            <div className="mt-3 grid grid-cols-3 gap-2 text-xs text-zinc-600">
              <div>
                <div className="font-mono-tech font-bold text-zinc-900">{ds.valid_images}</div>
                <div className="text-[11px]">Valid</div>
              </div>
              <div>
                <div className="font-mono-tech font-bold text-amber-700">{ds.duplicate_images}</div>
                <div className="text-[11px]">Duplicates</div>
              </div>
              <div>
                <div className="font-mono-tech font-bold text-emerald-700">
                  {ds.train_count}/{ds.val_count}/{ds.test_count}
                </div>
                <div className="text-[11px]">Tr/Val/Te</div>
              </div>
            </div>
          </button>
        ))}
      </div>

      {selected && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          {/* Class Distribution Chart */}
          <div className="lg:col-span-7 rounded-2xl bg-white border border-stone-200 p-5">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h2 className="font-display font-bold text-zinc-900 text-base">
                  Class Distribution — {selected.name} ({selected.version})
                </h2>
                <p className="text-xs text-zinc-500">{selected.license_info || selected.description}</p>
              </div>
              {isAdmin && (
                <button
                  type="button"
                  onClick={handleResplit}
                  disabled={busy}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-stone-300 bg-white hover:bg-stone-50 text-xs font-semibold"
                >
                  <Split className="w-3.5 h-3.5" /> Re-Split 70/15/15
                </button>
              )}
            </div>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={classChartData} margin={{ top: 8, right: 12, left: -14, bottom: 26 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E7E5E4" vertical={false} />
                  <XAxis dataKey="name" tick={{ fontSize: 10, fill: "#52525B" }} interval={0} angle={-18} textAnchor="end" />
                  <YAxis tick={{ fontSize: 11, fill: "#52525B" }} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#EA580C" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Upload Images Panel */}
          <div className="lg:col-span-5 rounded-2xl bg-white border border-stone-200 p-5 space-y-4">
            <h2 className="font-display font-bold text-zinc-900 text-base">
              Dataset Split & Quality Summary
            </h2>
            <div className="grid grid-cols-3 gap-3 text-center">
              <div className="p-3 rounded-xl bg-stone-50 border border-stone-200">
                <div className="font-mono-tech font-bold text-lg text-zinc-900">{selected.train_count}</div>
                <div className="text-[11px] text-zinc-500">Train (70%)</div>
              </div>
              <div className="p-3 rounded-xl bg-stone-50 border border-stone-200">
                <div className="font-mono-tech font-bold text-lg text-zinc-900">{selected.val_count}</div>
                <div className="text-[11px] text-zinc-500">Validation (15%)</div>
              </div>
              <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200">
                <div className="font-mono-tech font-bold text-lg text-emerald-700">{selected.test_count}</div>
                <div className="text-[11px] text-emerald-700">Held-Out Test</div>
              </div>
            </div>

            {isAdmin && (
              <form onSubmit={handleUploadImages} className="pt-3 border-t border-stone-200 space-y-3">
                <div className="text-xs font-semibold text-zinc-700">
                  Add Custom Labeled Fabric Images
                </div>
                <select
                  value={uploadCat}
                  onChange={(e) => setUploadCat(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl border border-stone-300 text-xs bg-white"
                >
                  {categories.map((c) => (
                    <option key={c.id} value={c.name}>
                      {c.name}
                    </option>
                  ))}
                </select>
                <input
                  type="file"
                  multiple
                  accept="image/*"
                  onChange={(e) => setUploadFiles(e.target.files)}
                  className="w-full text-xs text-zinc-600 file:mr-2 file:py-2 file:px-3 file:rounded-lg file:border-0 file:bg-orange-50 file:text-orange-700 file:font-semibold"
                />
                <button
                  type="submit"
                  disabled={busy || !uploadFiles}
                  className="w-full inline-flex items-center justify-center gap-1.5 py-2.5 rounded-xl bg-zinc-900 hover:bg-zinc-800 disabled:opacity-50 text-white text-xs font-semibold"
                >
                  <ImagePlus className="w-3.5 h-3.5" /> Upload, Validate & Deduplicate
                </button>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
