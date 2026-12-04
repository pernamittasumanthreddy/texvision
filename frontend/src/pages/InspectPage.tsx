import React, { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertCircle,
  CheckCircle2,
  Cpu,
  ImagePlus,
  Loader2,
  ScanLine,
  UploadCloud,
  X,
} from "lucide-react";
import { api, extractErrorMessage } from "../services/api";
import type { InspectionItem, ModelVersionItem } from "../types";

export const InspectPage: React.FC = () => {
  const navigate = useNavigate();
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [dragActive, setDragActive] = useState(false);

  const [batchId, setBatchId] = useState("BATCH-2026-A");
  const [fabricType, setFabricType] = useState("Woven Cotton");
  const [loomId, setLoomId] = useState("LOOM-01");
  const [notes, setNotes] = useState("");
  const [selectedModelId, setSelectedModelId] = useState<string>("");

  const [models, setModels] = useState<ModelVersionItem[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [stageText, setStageText] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get<ModelVersionItem[]>("/models/versions/")
      .then((res) => {
        const classifiers = res.data.filter(
          (m) =>
            m.status === "TRAINED" &&
            ["CNN", "RESNET50", "EFFICIENTNET_B0"].includes(m.architecture)
        );
        setModels(classifiers);
        const active = classifiers.find((m) => m.is_active);
        if (active) setSelectedModelId(String(active.id));
      })
      .catch(() => {});
  }, []);

  const handleSelectedFile = useCallback((f: File | null) => {
    setError("");
    if (!f) return;
    const validTypes = ["image/jpeg", "image/png", "image/bmp", "image/webp", "image/tiff"];
    if (!validTypes.includes(f.type) && !/\.(jpe?g|png|bmp|webp|tiff?)$/i.test(f.name)) {
      setError("Unsupported file format. Please upload JPG, PNG, BMP, WEBP, or TIFF.");
      return;
    }
    if (f.size > 15 * 1024 * 1024) {
      setError("Image file exceeds 15 MB upload limit.");
      return;
    }
    setFile(f);
    setPreviewUrl(URL.createObjectURL(f));
  }, []);

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleSelectedFile(e.dataTransfer.files[0]);
    }
  };

  const handleStartInspection = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      setError("Please select or drop a textile image first.");
      return;
    }

    setError("");
    setSubmitting(true);
    setStageText("Preprocessing fabric image & applying CLAHE normalization...");

    const formData = new FormData();
    formData.append("image", file);
    formData.append("batch_id", batchId);
    formData.append("fabric_type", fabricType);
    formData.append("loom_id", loomId);
    formData.append("notes", notes);
    if (selectedModelId) {
      formData.append("model_version_id", selectedModelId);
    }

    const timer = window.setTimeout(() => {
      setStageText("Running local PyTorch classification, localization & severity scoring...");
    }, 650);

    try {
      const res = await api.post<InspectionItem>("/detection/predict/", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      navigate(`/inspections/${res.data.id}`);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      window.clearTimeout(timer);
      setSubmitting(false);
      setStageText("");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold text-zinc-900">
          Fabric Image Inspection
        </h1>
        <p className="text-sm text-zinc-500 mt-0.5">
          Upload a textile swatch to run local AI defect classification, pixel localization, and quality grading.
        </p>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 flex items-center gap-3 text-sm text-rose-700">
          <AlertCircle className="w-5 h-5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <form onSubmit={handleStartInspection} className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: Drag & Drop Upload + Preview */}
        <div className="lg:col-span-7 space-y-4">
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragActive(true);
            }}
            onDragLeave={() => setDragActive(false)}
            onDrop={handleDrop}
            className={`relative rounded-2xl border-2 border-dashed transition-all p-6 text-center bg-white ${
              dragActive
                ? "border-orange-500 bg-orange-50/40"
                : "border-stone-300 hover:border-orange-400"
            }`}
          >
            {!previewUrl ? (
              <label className="cursor-pointer block py-12">
                <div className="w-14 h-14 mx-auto rounded-2xl bg-orange-50 text-orange-600 flex items-center justify-center mb-4">
                  <UploadCloud className="w-7 h-7" />
                </div>
                <p className="font-display font-bold text-zinc-900 text-base">
                  Drag & drop textile image here
                </p>
                <p className="text-xs text-zinc-500 mt-1.5">
                  or click to browse PNG, JPG, BMP, WEBP, TIFF (max 15 MB)
                </p>
                <span className="inline-flex items-center gap-1.5 mt-5 px-4 py-2 rounded-xl bg-zinc-900 text-white text-xs font-semibold">
                  <ImagePlus className="w-4 h-4" /> Select Fabric Image
                </span>
                <input
                  type="file"
                  accept="image/*"
                  className="hidden"
                  onChange={(e) => handleSelectedFile(e.target.files?.[0] || null)}
                />
              </label>
            ) : (
              <div className="space-y-3">
                <div className="relative rounded-xl overflow-hidden bg-zinc-900 border border-stone-200 flex items-center justify-center max-h-[380px]">
                  <img
                    src={previewUrl}
                    alt="Selected fabric swatch"
                    className="max-h-[380px] w-auto object-contain"
                  />
                  {submitting && (
                    <>
                      <div className="animate-scan-sweep absolute left-0 right-0 h-1 bg-orange-400 shadow-[0_0_20px_5px_rgba(249,115,22,0.75)]" />
                      <div className="absolute inset-0 bg-zinc-950/55 backdrop-blur-[1px] flex flex-col items-center justify-center text-white p-4">
                        <Loader2 className="w-9 h-9 animate-spin text-orange-400 mb-3" />
                        <p className="text-sm font-semibold">{stageText}</p>
                      </div>
                    </>
                  )}
                  {!submitting && (
                    <button
                      type="button"
                      onClick={() => {
                        setFile(null);
                        setPreviewUrl(null);
                      }}
                      className="absolute top-3 right-3 p-1.5 rounded-lg bg-zinc-900/80 text-white hover:bg-rose-600 transition"
                      title="Remove image"
                    >
                      <X className="w-4 h-4" />
                    </button>
                  )}
                </div>
                <div className="flex items-center justify-between text-xs text-zinc-600 px-1">
                  <span className="inline-flex items-center gap-1.5 font-medium text-emerald-700">
                    <CheckCircle2 className="w-4 h-4" /> Validated: {file?.name}
                  </span>
                  <span className="font-mono-tech">
                    {file ? `${(file.size / 1024).toFixed(1)} KB` : ""}
                  </span>
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Right: Inspection Parameters & Run */}
        <div className="lg:col-span-5 space-y-4">
          <div className="rounded-2xl bg-white border border-stone-200 p-6 space-y-4">
            <h2 className="font-display font-bold text-zinc-900 text-base">
              Inspection Parameters
            </h2>

            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1.5">
                AI Vision Model
              </label>
              <div className="relative">
                <Cpu className="w-4 h-4 text-zinc-400 absolute left-3 top-1/2 -translate-y-1/2" />
                <select
                  value={selectedModelId}
                  onChange={(e) => setSelectedModelId(e.target.value)}
                  className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-stone-300 text-sm bg-white focus:outline-none focus:border-orange-500"
                >
                  {models.length === 0 ? (
                    <option value="">Active Default Model (Pending if none trained)</option>
                  ) : (
                    models.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name} ({m.version_tag})
                        {m.accuracy !== null ? ` — ${(m.accuracy * 100).toFixed(1)}% Acc` : ""}
                        {m.is_active ? " [Active]" : ""}
                      </option>
                    ))
                  )}
                </select>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-zinc-700 mb-1.5">
                  Batch / Lot ID
                </label>
                <input
                  type="text"
                  value={batchId}
                  onChange={(e) => setBatchId(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl border border-stone-300 text-sm focus:outline-none focus:border-orange-500"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-zinc-700 mb-1.5">
                  Loom Machine ID
                </label>
                <input
                  type="text"
                  value={loomId}
                  onChange={(e) => setLoomId(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl border border-stone-300 text-sm focus:outline-none focus:border-orange-500"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1.5">
                Fabric Structure / Material
              </label>
              <input
                type="text"
                value={fabricType}
                onChange={(e) => setFabricType(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-stone-300 text-sm focus:outline-none focus:border-orange-500"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1.5">
                Inspector Notes
              </label>
              <textarea
                rows={3}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Optional shift or roll observations..."
                className="w-full px-3 py-2 rounded-xl border border-stone-300 text-sm focus:outline-none focus:border-orange-500"
              />
            </div>

            <button
              type="submit"
              disabled={!file || submitting}
              className="w-full py-3 px-4 rounded-xl bg-orange-600 hover:bg-orange-700 disabled:opacity-50 text-white text-sm font-semibold flex items-center justify-center gap-2 shadow-sm transition"
            >
              {submitting ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" /> Analyzing Fabric...
                </>
              ) : (
                <>
                  <ScanLine className="w-4 h-4" /> Start AI Quality Inspection
                </>
              )}
            </button>
          </div>
        </div>
      </form>
    </div>
  );
};
