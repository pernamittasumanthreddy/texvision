import React, { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  AlertCircle,
  ArrowUpRight,
  CheckCircle2,
  Cpu,
  ImagePlus,
  Layers,
  Loader2,
  ScanLine,
  UploadCloud,
  X,
} from "lucide-react";
import { QualityStatusBadge, SeverityBadge } from "../components/StatusBadges";
import { api, extractErrorMessage } from "../services/api";
import type { InspectionItem, ModelVersionItem } from "../types";

interface BatchResponse {
  summary: {
    total: number;
    pass_count: number;
    warning_count: number;
    fail_count: number;
    pending_count: number;
  };
  inspections: InspectionItem[];
}

export const InspectPage: React.FC = () => {
  const navigate = useNavigate();
  const [mode, setMode] = useState<"single" | "batch">("single");
  const [file, setFile] = useState<File | null>(null);
  const [batchFiles, setBatchFiles] = useState<File[]>([]);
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
  const [batchResult, setBatchResult] = useState<BatchResponse | null>(null);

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

  const validateFile = (f: File): string | null => {
    const validTypes = ["image/jpeg", "image/png", "image/bmp", "image/webp", "image/tiff"];
    if (!validTypes.includes(f.type) && !/\.(jpe?g|png|bmp|webp|tiff?)$/i.test(f.name)) {
      return `Unsupported format for ${f.name}. Upload JPG, PNG, BMP, WEBP, or TIFF.`;
    }
    if (f.size > 15 * 1024 * 1024) {
      return `${f.name} exceeds 15 MB upload limit.`;
    }
    return null;
  };

  const handleSelectedFiles = useCallback(
    (fileList: FileList | null) => {
      setError("");
      setBatchResult(null);
      if (!fileList || fileList.length === 0) return;

      if (mode === "single") {
        const f = fileList[0];
        const errMsg = validateFile(f);
        if (errMsg) {
          setError(errMsg);
          return;
        }
        setFile(f);
        setPreviewUrl(URL.createObjectURL(f));
      } else {
        const incoming = Array.from(fileList).slice(0, 20);
        for (const f of incoming) {
          const errMsg = validateFile(f);
          if (errMsg) {
            setError(errMsg);
            return;
          }
        }
        setBatchFiles(incoming);
      }
    },
    [mode]
  );

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragActive(false);
    handleSelectedFiles(e.dataTransfer.files);
  };

  const handleStartInspection = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setBatchResult(null);

    if (mode === "single") {
      if (!file) {
        setError("Please select or drop a textile image first.");
        return;
      }
      setSubmitting(true);
      setStageText("Preprocessing fabric image & applying CLAHE normalization...");
      const formData = new FormData();
      formData.append("image", file);
      formData.append("batch_id", batchId);
      formData.append("fabric_type", fabricType);
      formData.append("loom_id", loomId);
      formData.append("notes", notes);
      if (selectedModelId) formData.append("model_version_id", selectedModelId);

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
    } else {
      if (batchFiles.length === 0) {
        setError("Please select up to 20 textile images for batch inspection.");
        return;
      }
      setSubmitting(true);
      setStageText(`Running local inference across ${batchFiles.length} textile swatches...`);
      const formData = new FormData();
      batchFiles.forEach((f) => formData.append("images", f));
      formData.append("batch_id", batchId);
      formData.append("fabric_type", fabricType);
      formData.append("loom_id", loomId);
      formData.append("notes", notes);
      if (selectedModelId) formData.append("model_version_id", selectedModelId);

      try {
        const res = await api.post<BatchResponse>("/detection/predict-batch/", formData, {
          headers: { "Content-Type": "multipart/form-data" },
        });
        setBatchResult(res.data);
      } catch (err) {
        setError(extractErrorMessage(err));
      } finally {
        setSubmitting(false);
        setStageText("");
      }
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold text-zinc-900">
            Fabric Image Inspection
          </h1>
          <p className="text-sm text-zinc-500 mt-0.5">
            Upload a single swatch or a multi-image batch for local AI classification, localization, and grading.
          </p>
        </div>

        <div className="inline-flex rounded-xl border border-stone-200 bg-white p-1">
          <button
            type="button"
            onClick={() => {
              setMode("single");
              setError("");
            }}
            className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-semibold transition ${
              mode === "single" ? "bg-orange-600 text-white" : "text-zinc-600 hover:text-zinc-900"
            }`}
          >
            <ScanLine className="w-3.5 h-3.5" /> Single Swatch
          </button>
          <button
            type="button"
            onClick={() => {
              setMode("batch");
              setError("");
            }}
            className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-semibold transition ${
              mode === "batch" ? "bg-orange-600 text-white" : "text-zinc-600 hover:text-zinc-900"
            }`}
          >
            <Layers className="w-3.5 h-3.5" /> Batch Queue (Up to 20)
          </button>
        </div>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 flex items-center gap-3 text-sm text-rose-700">
          <AlertCircle className="w-5 h-5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <form onSubmit={handleStartInspection} className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 space-y-4">
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragActive(true);
            }}
            onDragLeave={() => setDragActive(false)}
            onDrop={handleDrop}
            className={`relative rounded-2xl border-2 border-dashed transition-all p-6 text-center bg-white ${
              dragActive ? "border-orange-500 bg-orange-50/40" : "border-stone-300 hover:border-orange-400"
            }`}
          >
            {mode === "single" ? (
              !previewUrl ? (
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
                    onChange={(e) => handleSelectedFiles(e.target.files)}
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
              )
            ) : batchFiles.length === 0 ? (
              <label className="cursor-pointer block py-12">
                <div className="w-14 h-14 mx-auto rounded-2xl bg-orange-50 text-orange-600 flex items-center justify-center mb-4">
                  <Layers className="w-7 h-7" />
                </div>
                <p className="font-display font-bold text-zinc-900 text-base">
                  Drop multiple textile swatches for batch queue
                </p>
                <p className="text-xs text-zinc-500 mt-1.5">
                  Select up to 20 images per batch run
                </p>
                <span className="inline-flex items-center gap-1.5 mt-5 px-4 py-2 rounded-xl bg-zinc-900 text-white text-xs font-semibold">
                  <ImagePlus className="w-4 h-4" /> Select Batch Images
                </span>
                <input
                  type="file"
                  multiple
                  accept="image/*"
                  className="hidden"
                  onChange={(e) => handleSelectedFiles(e.target.files)}
                />
              </label>
            ) : (
              <div className="space-y-3 text-left">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-zinc-800">
                    Queued Swatches ({batchFiles.length}/20)
                  </span>
                  <button
                    type="button"
                    onClick={() => setBatchFiles([])}
                    className="text-xs font-semibold text-rose-600 hover:underline"
                  >
                    Clear Queue
                  </button>
                </div>
                <div className="max-h-64 overflow-y-auto divide-y divide-stone-100 border border-stone-200 rounded-xl">
                  {batchFiles.map((bf, i) => (
                    <div key={i} className="px-3 py-2 flex items-center justify-between text-xs">
                      <span className="font-medium text-zinc-800 truncate">{bf.name}</span>
                      <span className="font-mono-tech text-zinc-500">
                        {(bf.size / 1024).toFixed(1)} KB
                      </span>
                    </div>
                  ))}
                </div>
                {submitting && (
                  <div className="p-3 rounded-xl bg-orange-50 border border-orange-200 flex items-center gap-2 text-xs font-semibold text-orange-800">
                    <Loader2 className="w-4 h-4 animate-spin" /> {stageText}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>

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
              disabled={(mode === "single" ? !file : batchFiles.length === 0) || submitting}
              className="w-full py-3 px-4 rounded-xl bg-orange-600 hover:bg-orange-700 disabled:opacity-50 text-white text-sm font-semibold flex items-center justify-center gap-2 shadow-sm transition"
            >
              {submitting ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" /> Analyzing Fabric...
                </>
              ) : mode === "single" ? (
                <>
                  <ScanLine className="w-4 h-4" /> Start AI Quality Inspection
                </>
              ) : (
                <>
                  <Layers className="w-4 h-4" /> Run Batch Inspection ({batchFiles.length})
                </>
              )}
            </button>
          </div>
        </div>
      </form>

      {batchResult && (
        <div className="rounded-2xl bg-white border border-stone-200 overflow-hidden">
          <div className="px-5 py-4 border-b border-stone-200 flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-display font-bold text-zinc-900 text-base">
              Batch Inspection Results ({batchResult.summary.total} processed)
            </h2>
            <div className="flex items-center gap-3 text-xs font-semibold">
              <span className="text-emerald-700">PASS: {batchResult.summary.pass_count}</span>
              <span className="text-amber-700">WARNING: {batchResult.summary.warning_count}</span>
              <span className="text-rose-700">FAIL: {batchResult.summary.fail_count}</span>
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-stone-50 text-xs font-semibold uppercase text-zinc-500 border-b border-stone-200">
                <tr>
                  <th className="px-4 py-2.5">Code</th>
                  <th className="px-4 py-2.5">Category</th>
                  <th className="px-4 py-2.5">Confidence</th>
                  <th className="px-4 py-2.5">Area %</th>
                  <th className="px-4 py-2.5">Severity</th>
                  <th className="px-4 py-2.5">Status</th>
                  <th className="px-4 py-2.5 text-right">View</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                {batchResult.inspections.map((ins) => (
                  <tr key={ins.id}>
                    <td className="px-4 py-2.5 font-mono-tech text-xs font-bold">{ins.inspection_code}</td>
                    <td className="px-4 py-2.5 font-medium">{ins.predicted_category_name}</td>
                    <td className="px-4 py-2.5 font-mono-tech text-xs">{(ins.confidence_score * 100).toFixed(1)}%</td>
                    <td className="px-4 py-2.5 font-mono-tech text-xs">{ins.defect_area_percentage.toFixed(2)}%</td>
                    <td className="px-4 py-2.5"><SeverityBadge severity={ins.severity_level} /></td>
                    <td className="px-4 py-2.5"><QualityStatusBadge status={ins.quality_status} /></td>
                    <td className="px-4 py-2.5 text-right">
                      <Link
                        to={`/inspections/${ins.id}`}
                        className="inline-flex items-center gap-1 text-xs font-semibold text-orange-600 hover:underline"
                      >
                        Details <ArrowUpRight className="w-3.5 h-3.5" />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
