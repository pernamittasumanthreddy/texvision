import React, { useCallback, useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  Cpu,
  Download,
  FileSpreadsheet,
  FileText,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import { ImageComparisonViewer } from "../components/CompareSlider";
import { QualityStatusBadge, SeverityBadge } from "../components/StatusBadges";
import { api, extractErrorMessage } from "../services/api";
import type { InspectionItem, InspectionReportItem } from "../types";

export const InspectionResultPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [item, setItem] = useState<InspectionItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState("");
  const [error, setError] = useState("");

  const fetchDetail = useCallback(async () => {
    if (!id) return;
    setLoading(true);
    try {
      const res = await api.get<InspectionItem>(`/detection/results/${id}/`);
      setItem(res.data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    fetchDetail();
  }, [fetchDetail]);

  const handleDownloadReport = async (format: "PDF" | "CSV") => {
    if (!item) return;
    setBusyAction(format);
    try {
      const res = await api.post<InspectionReportItem>("/reports/generate/", {
        report_format: format,
        scope: "SINGLE",
        inspection_id: item.id,
        title: `Quality Report - ${item.inspection_code}`,
      });
      const dl = await api.get(`/reports/${res.data.id}/download/`, { responseType: "blob" });
      const blobUrl = URL.createObjectURL(dl.data);
      const a = document.createElement("a");
      a.href = blobUrl;
      a.download = `${res.data.report_code}.${format.toLowerCase()}`;
      a.click();
      URL.revokeObjectURL(blobUrl);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusyAction("");
    }
  };

  const handleReinspect = async () => {
    if (!item) return;
    setBusyAction("reinspect");
    try {
      const res = await api.post<InspectionItem>(`/inspections/${item.id}/reinspect/`, {});
      setItem(res.data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusyAction("");
    }
  };

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="h-10 w-64 bg-stone-200 rounded-lg animate-pulse" />
        <div className="h-96 bg-white border border-stone-200 rounded-2xl animate-pulse" />
      </div>
    );
  }

  if (!item) {
    return (
      <div className="rounded-2xl bg-white border border-stone-200 p-8 text-center">
        <p className="text-sm text-rose-600 font-medium">{error || "Inspection not found."}</p>
        <button
          type="button"
          onClick={() => navigate("/history")}
          className="mt-4 px-4 py-2 rounded-xl bg-zinc-900 text-white text-xs font-semibold"
        >
          Back to History
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Top Action Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => navigate("/history")}
            className="p-2 rounded-xl bg-white border border-stone-200 text-zinc-700 hover:bg-stone-100 transition"
          >
            <ArrowLeft className="w-4 h-4" />
          </button>
          <div>
            <div className="flex items-center gap-2.5">
              <h1 className="font-display text-2xl font-bold text-zinc-900 font-mono-tech">
                {item.inspection_code}
              </h1>
              <QualityStatusBadge status={item.quality_status} size="md" />
            </div>
            <p className="text-xs text-zinc-500 mt-1">
              {item.fabric_type} · Batch {item.batch_id || "—"} · Loom {item.loom_id || "—"} ·{" "}
              {new Date(item.created_at).toLocaleString()}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={handleReinspect}
            disabled={busyAction !== ""}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-white border border-stone-300 hover:bg-stone-100 text-xs font-semibold text-zinc-700 transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${busyAction === "reinspect" ? "animate-spin" : ""}`} />
            Re-Analyze
          </button>
          <button
            type="button"
            onClick={() => handleDownloadReport("CSV")}
            disabled={busyAction !== ""}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-white border border-stone-300 hover:bg-stone-100 text-xs font-semibold text-zinc-700 transition"
          >
            <FileSpreadsheet className="w-3.5 h-3.5 text-emerald-700" />
            {busyAction === "CSV" ? "Generating..." : "Export CSV"}
          </button>
          <button
            type="button"
            onClick={() => handleDownloadReport("PDF")}
            disabled={busyAction !== ""}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-orange-600 hover:bg-orange-700 text-white text-xs font-semibold shadow-xs transition"
          >
            <FileText className="w-3.5 h-3.5" />
            {busyAction === "PDF" ? "Generating PDF..." : "Download PDF Report"}
            <Download className="w-3 h-3" />
          </button>
        </div>
      </div>

      {/* KPI Metrics Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-3.5">
        <div className="rounded-xl bg-white border border-stone-200 p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
            Predicted Class
          </div>
          <div className="font-display font-bold text-base text-zinc-900 mt-1">
            {item.predicted_category_name}
          </div>
        </div>
        <div className="rounded-xl bg-white border border-stone-200 p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
            Confidence
          </div>
          <div className="font-mono-tech font-bold text-lg text-orange-600 mt-1">
            {(item.confidence_score * 100).toFixed(1)}%
          </div>
        </div>
        <div className="rounded-xl bg-white border border-stone-200 p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
            Affected Area
          </div>
          <div className="font-mono-tech font-bold text-lg text-zinc-900 mt-1">
            {item.defect_area_percentage.toFixed(2)}%
          </div>
          <div className="text-[11px] text-zinc-500">{item.defect_count} localized region(s)</div>
        </div>
        <div className="rounded-xl bg-white border border-stone-200 p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
            Severity Rating
          </div>
          <div className="mt-1.5 flex items-center gap-2">
            <SeverityBadge severity={item.severity_level} />
            <span className="font-mono-tech text-xs text-zinc-600">
              score {item.severity_score.toFixed(2)}
            </span>
          </div>
        </div>
        <div className="rounded-xl bg-white border border-stone-200 p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
            Model & Latency
          </div>
          <div className="font-semibold text-xs text-zinc-900 mt-1.5 flex items-center gap-1.5">
            <Cpu className="w-3.5 h-3.5 text-orange-600 shrink-0" />
            <span className="truncate">{item.model_version_name}</span>
          </div>
          <div className="font-mono-tech text-[11px] text-zinc-500 mt-0.5">
            {item.inference_time_ms.toFixed(1)} ms · {item.image_width}×{item.image_height}px
          </div>
        </div>
      </div>

      {/* Explainable Rationale Banner */}
      {item.status_explanation && (
        <div className="rounded-2xl bg-white border border-stone-200 p-5 flex items-start gap-3.5">
          <div className="w-9 h-9 rounded-xl bg-orange-50 text-orange-600 flex items-center justify-center shrink-0">
            <ShieldCheck className="w-5 h-5" />
          </div>
          <div>
            <div className="text-xs font-bold uppercase tracking-wider text-zinc-500">
              Severity & Quality Decision Rationale
            </div>
            <p className="text-sm text-zinc-800 mt-1 leading-relaxed">
              {item.status_explanation}
            </p>
          </div>
        </div>
      )}

      {/* Visual Comparison Viewer */}
      <div className="rounded-2xl bg-white border border-stone-200 p-5">
        <h2 className="font-display font-bold text-zinc-900 text-base mb-3">
          Visual Defect Localization & Comparison
        </h2>
        <ImageComparisonViewer
          originalUrl={item.original_image_url}
          annotatedUrl={item.annotated_image_url}
          maskUrl={item.mask_image_url}
        />
      </div>

      {/* Bottom Grid: Bounding Boxes + Alternative Predictions */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="lg:col-span-2 rounded-2xl bg-white border border-stone-200 overflow-hidden">
          <div className="px-5 py-4 border-b border-stone-200">
            <h2 className="font-display font-bold text-zinc-900 text-base">
              Detected Defect Regions ({item.detections?.length || 0})
            </h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-stone-50 text-xs font-semibold uppercase text-zinc-500 border-b border-stone-200">
                <tr>
                  <th className="px-4 py-2.5">#</th>
                  <th className="px-4 py-2.5">Defect Label</th>
                  <th className="px-4 py-2.5">Confidence</th>
                  <th className="px-4 py-2.5">Location (x, y)</th>
                  <th className="px-4 py-2.5">Dimensions (w × h)</th>
                  <th className="px-4 py-2.5">Area</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                {item.detections && item.detections.length > 0 ? (
                  item.detections.map((d, idx) => (
                    <tr key={d.id}>
                      <td className="px-4 py-2.5 font-mono-tech text-xs text-zinc-500">#{idx + 1}</td>
                      <td className="px-4 py-2.5 font-medium text-zinc-900">{d.label}</td>
                      <td className="px-4 py-2.5 font-mono-tech text-xs">
                        {(d.confidence * 100).toFixed(1)}%
                      </td>
                      <td className="px-4 py-2.5 font-mono-tech text-xs">
                        ({d.bbox_x}, {d.bbox_y})
                      </td>
                      <td className="px-4 py-2.5 font-mono-tech text-xs">
                        {d.bbox_width} × {d.bbox_height} px
                      </td>
                      <td className="px-4 py-2.5 font-mono-tech text-xs">
                        {d.area_px} px ({d.area_percentage.toFixed(2)}%)
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={6} className="px-4 py-6 text-center text-xs text-zinc-400">
                      No localized defect bounding boxes flagged on this swatch.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rounded-2xl bg-white border border-stone-200 p-5">
          <h2 className="font-display font-bold text-zinc-900 text-base mb-3">
            Alternative Predictions
          </h2>
          <div className="space-y-3">
            <div className="space-y-1">
              <div className="flex justify-between text-xs font-semibold text-zinc-900">
                <span>{item.predicted_category_name} (Top-1)</span>
                <span className="font-mono-tech">{(item.confidence_score * 100).toFixed(1)}%</span>
              </div>
              <div className="h-2 rounded-full bg-stone-100 overflow-hidden">
                <div
                  className="h-full bg-orange-600 rounded-full"
                  style={{ width: `${Math.min(100, item.confidence_score * 100)}%` }}
                />
              </div>
            </div>
            {(item.alternative_predictions || []).map((alt, idx) => (
              <div key={idx} className="space-y-1">
                <div className="flex justify-between text-xs text-zinc-600">
                  <span>{alt.category}</span>
                  <span className="font-mono-tech">{(alt.confidence * 100).toFixed(1)}%</span>
                </div>
                <div className="h-2 rounded-full bg-stone-100 overflow-hidden">
                  <div
                    className="h-full bg-zinc-400 rounded-full"
                    style={{ width: `${Math.min(100, alt.confidence * 100)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
