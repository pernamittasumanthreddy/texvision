import React, { useCallback, useEffect, useState } from "react";
import { Download, FileSpreadsheet, FileText, Plus } from "lucide-react";
import { api, extractErrorMessage } from "../services/api";
import type { InspectionItem, InspectionReportItem, PaginatedResponse } from "../types";

export const ReportsPage: React.FC = () => {
  const [reports, setReports] = useState<InspectionReportItem[]>([]);
  const [inspections, setInspections] = useState<InspectionItem[]>([]);
  const [scope, setScope] = useState<"BATCH" | "SINGLE">("BATCH");
  const [format, setFormat] = useState<"PDF" | "CSV">("PDF");
  const [inspectionId, setInspectionId] = useState<string>("");
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [title, setTitle] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const loadReports = useCallback(async () => {
    const [rRes, iRes] = await Promise.all([
      api.get<PaginatedResponse<InspectionReportItem>>("/reports/"),
      api.get<PaginatedResponse<InspectionItem>>("/inspections/"),
    ]);
    setReports(rRes.data.results);
    setInspections(iRes.data.results);
    if (iRes.data.results.length > 0 && !inspectionId) {
      setInspectionId(String(iRes.data.results[0].id));
    }
  }, [inspectionId]);

  useEffect(() => {
    loadReports();
  }, [loadReports]);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.post("/reports/generate/", {
        title: title || undefined,
        report_format: format,
        scope,
        inspection_id: scope === "SINGLE" ? Number(inspectionId) : null,
        quality_status: scope === "BATCH" ? statusFilter : "",
      });
      setTitle("");
      await loadReports();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleDownload = async (r: InspectionReportItem) => {
    const res = await api.get(`/reports/${r.id}/download/`, { responseType: "blob" });
    const url = URL.createObjectURL(res.data);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${r.report_code}.${r.report_format.toLowerCase()}`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold text-zinc-900">
          Quality Inspection Reports
        </h1>
        <p className="text-sm text-zinc-500 mt-0.5">
          Generate and download audit-ready PDF reports with defect imagery and CSV exports.
        </p>
      </div>

      {error && (
        <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-xs font-medium text-rose-700">
          {error}
        </div>
      )}

      {/* Generator Card */}
      <form
        onSubmit={handleGenerate}
        className="rounded-2xl bg-white border border-stone-200 p-5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4 items-end"
      >
        <div>
          <label className="block text-xs font-semibold text-zinc-700 mb-1">Report Scope</label>
          <select
            value={scope}
            onChange={(e) => setScope(e.target.value as "BATCH" | "SINGLE")}
            className="w-full px-3 py-2 rounded-xl border border-stone-300 text-sm bg-white"
          >
            <option value="BATCH">Batch Summary</option>
            <option value="SINGLE">Single Inspection</option>
          </select>
        </div>

        <div>
          <label className="block text-xs font-semibold text-zinc-700 mb-1">Format</label>
          <select
            value={format}
            onChange={(e) => setFormat(e.target.value as "PDF" | "CSV")}
            className="w-full px-3 py-2 rounded-xl border border-stone-300 text-sm bg-white"
          >
            <option value="PDF">PDF Document</option>
            <option value="CSV">CSV Spreadsheet</option>
          </select>
        </div>

        {scope === "SINGLE" ? (
          <div>
            <label className="block text-xs font-semibold text-zinc-700 mb-1">Inspection</label>
            <select
              value={inspectionId}
              onChange={(e) => setInspectionId(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-stone-300 text-sm bg-white"
            >
              {inspections.map((ins) => (
                <option key={ins.id} value={ins.id}>
                  {ins.inspection_code} ({ins.quality_status})
                </option>
              ))}
            </select>
          </div>
        ) : (
          <div>
            <label className="block text-xs font-semibold text-zinc-700 mb-1">Quality Filter</label>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-stone-300 text-sm bg-white"
            >
              <option value="">All Inspections</option>
              <option value="PASS">PASS Only</option>
              <option value="WARNING">WARNING Only</option>
              <option value="FAIL">FAIL Only</option>
            </select>
          </div>
        )}

        <div>
          <label className="block text-xs font-semibold text-zinc-700 mb-1">Report Title</label>
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Optional custom title"
            className="w-full px-3 py-2 rounded-xl border border-stone-300 text-sm"
          />
        </div>

        <button
          type="submit"
          disabled={busy}
          className="inline-flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl bg-orange-600 hover:bg-orange-700 disabled:opacity-50 text-white text-xs font-semibold shadow-xs transition"
        >
          <Plus className="w-4 h-4" /> {busy ? "Generating..." : "Generate Report"}
        </button>
      </form>

      {/* Reports Table */}
      <div className="rounded-2xl bg-white border border-stone-200 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-stone-50 text-xs font-semibold uppercase text-zinc-500 border-b border-stone-200">
              <tr>
                <th className="px-5 py-3">Report Code</th>
                <th className="px-5 py-3">Title</th>
                <th className="px-5 py-3">Format</th>
                <th className="px-5 py-3">Scope</th>
                <th className="px-5 py-3">Records</th>
                <th className="px-5 py-3">Generated By</th>
                <th className="px-5 py-3 text-right">Download</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100">
              {reports.map((r) => (
                <tr key={r.id} className="hover:bg-stone-50/70">
                  <td className="px-5 py-3 font-mono-tech text-xs font-bold text-zinc-900">
                    {r.report_code}
                  </td>
                  <td className="px-5 py-3 font-medium text-zinc-800">{r.title}</td>
                  <td className="px-5 py-3">
                    <span className="inline-flex items-center gap-1 text-xs font-semibold">
                      {r.report_format === "PDF" ? (
                        <FileText className="w-3.5 h-3.5 text-orange-600" />
                      ) : (
                        <FileSpreadsheet className="w-3.5 h-3.5 text-emerald-700" />
                      )}
                      {r.report_format}
                    </span>
                  </td>
                  <td className="px-5 py-3 text-xs text-zinc-600">{r.scope}</td>
                  <td className="px-5 py-3 font-mono-tech text-xs">
                    {r.summary_stats?.total_records ?? 1}
                  </td>
                  <td className="px-5 py-3 text-xs text-zinc-600">{r.generated_by_username}</td>
                  <td className="px-5 py-3 text-right">
                    <button
                      type="button"
                      onClick={() => handleDownload(r)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-zinc-900 hover:bg-orange-600 text-white text-xs font-semibold transition"
                    >
                      <Download className="w-3.5 h-3.5" /> Download
                    </button>
                  </td>
                </tr>
              ))}
              {reports.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-5 py-8 text-center text-sm text-zinc-400">
                    No reports generated yet. Use the form above to export PDF or CSV quality reports.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
