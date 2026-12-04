import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertOctagon,
  ArrowUpRight,
  CheckCircle2,
  Cpu,
  ScanSearch,
  ShieldAlert,
  Timer,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { QualityStatusBadge, SeverityBadge } from "../components/StatusBadges";
import { api } from "../services/api";
import type { DashboardAnalytics } from "../types";

export const DashboardPage: React.FC = () => {
  const [data, setData] = useState<DashboardAnalytics | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get<DashboardAnalytics>("/analytics/dashboard/")
      .then((res) => setData(res.data))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="h-8 w-56 rounded-lg bg-stone-200 animate-pulse" />
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-28 rounded-2xl bg-white border border-stone-200 animate-pulse" />
          ))}
        </div>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="rounded-2xl bg-white border border-stone-200 p-8 text-center text-sm text-zinc-500">
        Unable to load dashboard analytics.
      </div>
    );
  }

  const s = data.summary;
  const severityColors: Record<string, string> = {
    NONE: "#16A34A",
    LOW: "#84CC16",
    MEDIUM: "#EA580C",
    HIGH: "#DC2626",
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-zinc-900">
            Quality Inspection Overview
          </h1>
          <p className="text-sm text-zinc-500 mt-0.5">
            Real-time production defect telemetry and local computer vision diagnostics.
          </p>
        </div>

        <div className="flex items-center gap-3">
          {data.active_model ? (
            <Link
              to="/models"
              className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-white border border-stone-200 text-xs font-semibold text-zinc-700 hover:border-orange-300 transition"
            >
              <Cpu className="w-4 h-4 text-orange-600" />
              <span>
                Active: {data.active_model.architecture} ({data.active_model.version_tag})
              </span>
              {data.active_model.accuracy !== null && (
                <span className="px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-700 font-mono-tech">
                  {(data.active_model.accuracy * 100).toFixed(1)}%
                </span>
              )}
            </Link>
          ) : (
            <Link
              to="/models"
              className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-amber-50 border border-amber-200 text-xs font-semibold text-amber-800"
            >
              No Active Model — Train in Model Management
            </Link>
          )}
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-2xl bg-white border border-stone-200 p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-zinc-500">
              Total Inspected
            </span>
            <div className="w-9 h-9 rounded-xl bg-stone-100 text-zinc-700 flex items-center justify-center">
              <ScanSearch className="w-4 h-4" />
            </div>
          </div>
          <div className="font-display text-3xl font-bold text-zinc-900 mt-3">
            {s.total_inspections}
          </div>
          <div className="text-xs text-zinc-500 mt-1">
            Avg inference: <span className="font-mono-tech font-medium text-zinc-800">{s.avg_inference_ms} ms</span>
          </div>
        </div>

        <div className="rounded-2xl bg-white border border-stone-200 p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-zinc-500">
              Defective Swatches
            </span>
            <div className="w-9 h-9 rounded-xl bg-orange-50 text-orange-600 flex items-center justify-center">
              <AlertOctagon className="w-4 h-4" />
            </div>
          </div>
          <div className="font-display text-3xl font-bold text-orange-600 mt-3">
            {s.defective_images}
          </div>
          <div className="text-xs text-zinc-500 mt-1">
            Detection rate: <span className="font-semibold text-zinc-800">{s.defect_detection_rate_pct}%</span>
          </div>
        </div>

        <div className="rounded-2xl bg-white border border-stone-200 p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-zinc-500">
              Defect-Free Fabric
            </span>
            <div className="w-9 h-9 rounded-xl bg-emerald-50 text-emerald-700 flex items-center justify-center">
              <CheckCircle2 className="w-4 h-4" />
            </div>
          </div>
          <div className="font-display text-3xl font-bold text-emerald-700 mt-3">
            {s.defect_free_images}
          </div>
          <div className="text-xs text-zinc-500 mt-1">
            Pass rate: <span className="font-semibold text-emerald-700">{s.pass_rate_pct}%</span>
          </div>
        </div>

        <div className="rounded-2xl bg-white border border-stone-200 p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-zinc-500">
              Mean Confidence
            </span>
            <div className="w-9 h-9 rounded-xl bg-amber-50 text-amber-700 flex items-center justify-center">
              <ShieldAlert className="w-4 h-4" />
            </div>
          </div>
          <div className="font-display text-3xl font-bold text-zinc-900 mt-3">
            {s.avg_confidence_pct}%
          </div>
          <div className="text-xs text-zinc-500 mt-1">
            Fail: <span className="font-semibold text-rose-600">{s.fail_count}</span> · Warning:{" "}
            <span className="font-semibold text-amber-700">{s.warning_count}</span>
          </div>
        </div>
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Category Distribution */}
        <div className="lg:col-span-2 rounded-2xl bg-white border border-stone-200 p-5">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="font-display font-bold text-zinc-900 text-base">
                Defect Category Distribution
              </h2>
              <p className="text-xs text-zinc-500">
                Breakdown of inspected fabric classifications
              </p>
            </div>
            <Link to="/analytics" className="text-xs font-semibold text-orange-600 hover:underline">
              Full Analytics →
            </Link>
          </div>
          <div className="h-64">
            {data.category_distribution.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.category_distribution} margin={{ top: 8, right: 12, left: -12, bottom: 20 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E7E5E4" vertical={false} />
                  <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#52525B" }} interval={0} angle={-15} textAnchor="end" />
                  <YAxis tick={{ fontSize: 11, fill: "#52525B" }} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{
                      borderRadius: "12px",
                      border: "1px solid #E7E5E4",
                      fontSize: "12px",
                    }}
                  />
                  <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                    {data.category_distribution.map((entry, idx) => (
                      <Cell key={idx} fill={entry.color || "#EA580C"} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-sm text-zinc-400">
                Run an inspection to view defect distribution.
              </div>
            )}
          </div>
        </div>

        {/* Severity Distribution */}
        <div className="rounded-2xl bg-white border border-stone-200 p-5">
          <h2 className="font-display font-bold text-zinc-900 text-base">
            Severity Breakdown
          </h2>
          <p className="text-xs text-zinc-500 mb-4">
            Configured threshold classifications
          </p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.severity_distribution} layout="vertical" margin={{ top: 5, right: 20, left: 10, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E7E5E4" horizontal={false} />
                <XAxis type="number" tick={{ fontSize: 11, fill: "#52525B" }} allowDecimals={false} />
                <YAxis type="category" dataKey="severity" tick={{ fontSize: 11, fill: "#18181B", fontWeight: 600 }} width={64} />
                <Tooltip contentStyle={{ borderRadius: "12px", border: "1px solid #E7E5E4", fontSize: "12px" }} />
                <Bar dataKey="count" radius={[0, 6, 6, 0]}>
                  {data.severity_distribution.map((entry, idx) => (
                    <Cell key={idx} fill={severityColors[entry.severity] || "#EA580C"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Daily Trend Chart */}
      <div className="rounded-2xl bg-white border border-stone-200 p-5">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="font-display font-bold text-zinc-900 text-base">
              Daily Inspection Trends
            </h2>
            <p className="text-xs text-zinc-500">
              Total vs defective vs defect-free inspections over time
            </p>
          </div>
        </div>
        <div className="h-60">
          {data.daily_trends.length > 0 ? (
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.daily_trends} margin={{ top: 8, right: 16, left: -12, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E7E5E4" />
                <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#52525B" }} />
                <YAxis tick={{ fontSize: 11, fill: "#52525B" }} allowDecimals={false} />
                <Tooltip contentStyle={{ borderRadius: "12px", border: "1px solid #E7E5E4", fontSize: "12px" }} />
                <Area type="monotone" dataKey="defect_free" name="Defect-Free" stroke="#16A34A" fill="#DCFCE7" strokeWidth={2} />
                <Area type="monotone" dataKey="defective" name="Defective" stroke="#EA580C" fill="#FFEDD5" strokeWidth={2} />
              </AreaChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-full flex items-center justify-center text-sm text-zinc-400">
              Daily inspection trends will appear as batches are inspected.
            </div>
          )}
        </div>
      </div>

      {/* Recent Inspections */}
      <div className="rounded-2xl bg-white border border-stone-200 overflow-hidden">
        <div className="px-5 py-4 border-b border-stone-200 flex items-center justify-between">
          <div>
            <h2 className="font-display font-bold text-zinc-900 text-base">
              Recent Inspections
            </h2>
            <p className="text-xs text-zinc-500">Latest fabric swatches processed by the vision engine</p>
          </div>
          <Link to="/history" className="text-xs font-semibold text-orange-600 hover:underline">
            View All History →
          </Link>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-stone-50 text-xs font-semibold uppercase tracking-wider text-zinc-500 border-b border-stone-200">
              <tr>
                <th className="px-5 py-3">Inspection ID</th>
                <th className="px-5 py-3">Category</th>
                <th className="px-5 py-3">Confidence</th>
                <th className="px-5 py-3">Affected Area</th>
                <th className="px-5 py-3">Severity</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3 text-right">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100">
              {data.recent_inspections.map((ins) => (
                <tr key={ins.id} className="hover:bg-stone-50/80 transition">
                  <td className="px-5 py-3 font-mono-tech text-xs font-semibold text-zinc-900">
                    {ins.inspection_code}
                    <div className="text-[11px] font-sans font-normal text-zinc-500">
                      {ins.fabric_type}
                    </div>
                  </td>
                  <td className="px-5 py-3 font-medium text-zinc-800">
                    {ins.predicted_category_name}
                  </td>
                  <td className="px-5 py-3 font-mono-tech text-xs">
                    {(ins.confidence_score * 100).toFixed(1)}%
                  </td>
                  <td className="px-5 py-3 font-mono-tech text-xs">
                    {ins.defect_area_percentage.toFixed(2)}%
                  </td>
                  <td className="px-5 py-3">
                    <SeverityBadge severity={ins.severity_level} />
                  </td>
                  <td className="px-5 py-3">
                    <QualityStatusBadge status={ins.quality_status} />
                  </td>
                  <td className="px-5 py-3 text-right">
                    <Link
                      to={`/inspections/${ins.id}`}
                      className="inline-flex items-center gap-1 text-xs font-semibold text-orange-600 hover:text-orange-700"
                    >
                      Inspect <ArrowUpRight className="w-3.5 h-3.5" />
                    </Link>
                  </td>
                </tr>
              ))}
              {data.recent_inspections.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-5 py-8 text-center text-sm text-zinc-400">
                    No inspections recorded yet. Upload a fabric image to start!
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
