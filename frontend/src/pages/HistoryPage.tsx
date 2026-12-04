import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowUpRight, Filter, Search, Trash2 } from "lucide-react";
import { QualityStatusBadge, SeverityBadge } from "../components/StatusBadges";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";
import type { DefectCategory, InspectionItem, PaginatedResponse } from "../types";

export const HistoryPage: React.FC = () => {
  const { user } = useAuth();
  const [items, setItems] = useState<InspectionItem[]>([]);
  const [totalCount, setTotalCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [severityFilter, setSeverityFilter] = useState("");
  const [defectFilter, setDefectFilter] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [categories, setCategories] = useState<DefectCategory[]>([]);

  useEffect(() => {
    api.get<DefectCategory[]>("/detection/categories/").then((r) => setCategories(r.data)).catch(() => {});
  }, []);

  const fetchHistory = useCallback(async () => {
    setLoading(true);
    try {
      const params: Record<string, string | number> = { page };
      if (search) params.search = search;
      if (statusFilter) params.quality_status = statusFilter;
      if (severityFilter) params.severity_level = severityFilter;
      if (defectFilter) params.defect_type = defectFilter;
      if (dateFrom) params.date_from = dateFrom;
      if (dateTo) params.date_to = dateTo;

      const res = await api.get<PaginatedResponse<InspectionItem>>("/inspections/", { params });
      setItems(res.data.results);
      setTotalCount(res.data.count);
    } finally {
      setLoading(false);
    }
  }, [page, search, statusFilter, severityFilter, defectFilter, dateFrom, dateTo]);

  useEffect(() => {
    fetchHistory();
  }, [fetchHistory]);

  const handleDelete = async (id: number) => {
    if (!window.confirm("Delete this inspection record permanently?")) return;
    await api.delete(`/inspections/${id}/`);
    fetchHistory();
  };

  const canModify = user?.role_code === "ADMIN" || user?.role_code === "QUALITY_INSPECTOR";

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold text-zinc-900">
            Inspection History
          </h1>
          <p className="text-sm text-zinc-500 mt-0.5">
            Search, filter, and audit all historical textile quality inspections ({totalCount} records).
          </p>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="rounded-2xl bg-white border border-stone-200 p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
        <div className="lg:col-span-2 relative">
          <Search className="w-4 h-4 text-zinc-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => {
              setPage(1);
              setSearch(e.target.value);
            }}
            placeholder="Search ID, batch, fabric, loom..."
            className="w-full pl-9 pr-3 py-2 rounded-xl border border-stone-300 text-sm focus:outline-none focus:border-orange-500"
          />
        </div>

        <select
          value={defectFilter}
          onChange={(e) => {
            setPage(1);
            setDefectFilter(e.target.value);
          }}
          className="px-3 py-2 rounded-xl border border-stone-300 text-sm bg-white"
        >
          <option value="">All Defect Types</option>
          {categories.map((c) => (
            <option key={c.id} value={c.slug}>
              {c.name}
            </option>
          ))}
        </select>

        <select
          value={severityFilter}
          onChange={(e) => {
            setPage(1);
            setSeverityFilter(e.target.value);
          }}
          className="px-3 py-2 rounded-xl border border-stone-300 text-sm bg-white"
        >
          <option value="">All Severities</option>
          <option value="NONE">NONE</option>
          <option value="LOW">LOW</option>
          <option value="MEDIUM">MEDIUM</option>
          <option value="HIGH">HIGH</option>
        </select>

        <select
          value={statusFilter}
          onChange={(e) => {
            setPage(1);
            setStatusFilter(e.target.value);
          }}
          className="px-3 py-2 rounded-xl border border-stone-300 text-sm bg-white"
        >
          <option value="">All Statuses</option>
          <option value="PASS">PASS</option>
          <option value="WARNING">WARNING</option>
          <option value="FAIL">FAIL</option>
          <option value="PENDING">PENDING</option>
        </select>

        <div className="flex items-center gap-1.5">
          <input
            type="date"
            value={dateFrom}
            onChange={(e) => {
              setPage(1);
              setDateFrom(e.target.value);
            }}
            className="w-full px-2 py-2 rounded-xl border border-stone-300 text-xs"
            title="From date"
          />
          <input
            type="date"
            value={dateTo}
            onChange={(e) => {
              setPage(1);
              setDateTo(e.target.value);
            }}
            className="w-full px-2 py-2 rounded-xl border border-stone-300 text-xs"
            title="To date"
          />
        </div>
      </div>

      {/* Table */}
      <div className="rounded-2xl bg-white border border-stone-200 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-stone-50 text-xs font-semibold uppercase tracking-wider text-zinc-500 border-b border-stone-200">
              <tr>
                <th className="px-4 py-3">Preview</th>
                <th className="px-4 py-3">Inspection ID</th>
                <th className="px-4 py-3">Predicted Defect</th>
                <th className="px-4 py-3">Confidence</th>
                <th className="px-4 py-3">Area %</th>
                <th className="px-4 py-3">Severity</th>
                <th className="px-4 py-3">Quality</th>
                <th className="px-4 py-3">Date</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100">
              {loading ? (
                <tr>
                  <td colSpan={9} className="px-4 py-8 text-center text-sm text-zinc-400">
                    Loading inspections...
                  </td>
                </tr>
              ) : items.length === 0 ? (
                <tr>
                  <td colSpan={9} className="px-4 py-10 text-center text-sm text-zinc-400">
                    <Filter className="w-5 h-5 mx-auto mb-2 text-zinc-300" />
                    No inspections match your current filters.
                  </td>
                </tr>
              ) : (
                items.map((ins) => (
                  <tr key={ins.id} className="hover:bg-stone-50/70 transition">
                    <td className="px-4 py-2.5">
                      <img
                        src={ins.annotated_image_url || ins.original_image_url || ""}
                        alt={ins.inspection_code}
                        className="w-14 h-14 rounded-lg object-cover border border-stone-200 bg-stone-100"
                      />
                    </td>
                    <td className="px-4 py-2.5">
                      <div className="font-mono-tech text-xs font-bold text-zinc-900">
                        {ins.inspection_code}
                      </div>
                      <div className="text-[11px] text-zinc-500">
                        {ins.batch_id || ins.fabric_type}
                      </div>
                    </td>
                    <td className="px-4 py-2.5 font-medium text-zinc-800">
                      {ins.predicted_category_name}
                    </td>
                    <td className="px-4 py-2.5 font-mono-tech text-xs">
                      {(ins.confidence_score * 100).toFixed(1)}%
                    </td>
                    <td className="px-4 py-2.5 font-mono-tech text-xs">
                      {ins.defect_area_percentage.toFixed(2)}%
                    </td>
                    <td className="px-4 py-2.5">
                      <SeverityBadge severity={ins.severity_level} />
                    </td>
                    <td className="px-4 py-2.5">
                      <QualityStatusBadge status={ins.quality_status} />
                    </td>
                    <td className="px-4 py-2.5 text-xs text-zinc-500 whitespace-nowrap">
                      {new Date(ins.created_at).toLocaleDateString()}
                    </td>
                    <td className="px-4 py-2.5 text-right whitespace-nowrap space-x-2">
                      <Link
                        to={`/inspections/${ins.id}`}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-orange-50 text-orange-700 hover:bg-orange-100 text-xs font-semibold transition"
                      >
                        View <ArrowUpRight className="w-3.5 h-3.5" />
                      </Link>
                      {canModify && (
                        <button
                          type="button"
                          onClick={() => handleDelete(ins.id)}
                          className="p-1.5 rounded-lg text-zinc-400 hover:text-rose-600 hover:bg-rose-50 transition"
                          title="Delete inspection"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        <div className="px-4 py-3 border-t border-stone-200 flex items-center justify-between text-xs text-zinc-500">
          <span>
            Showing page {page} · {totalCount} total records
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
              className="px-3 py-1.5 rounded-lg border border-stone-200 bg-white disabled:opacity-40 font-semibold text-zinc-700"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={page * 20 >= totalCount}
              onClick={() => setPage((p) => p + 1)}
              className="px-3 py-1.5 rounded-lg border border-stone-200 bg-white disabled:opacity-40 font-semibold text-zinc-700"
            >
              Next
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
