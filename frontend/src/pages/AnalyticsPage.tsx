import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../services/api";

interface DefectBreakdownResponse {
  categories: {
    category_id: number;
    name: string;
    color: string;
    is_defect_free: boolean;
    count: number;
    avg_confidence_pct: number;
    avg_area_pct: number;
    high_severity_count: number;
    fail_count: number;
  }[];
  severity_breakdown: {
    severity: string;
    count: number;
    avg_area_pct: number;
  }[];
}

interface TrendsResponse {
  daily: {
    date: string;
    total: number;
    defective: number;
    defect_free: number;
    pass_rate_pct: number;
    avg_defect_area_pct: number;
  }[];
  monthly: {
    month: string;
    total: number;
    pass_count: number;
    warning_count: number;
    fail_count: number;
  }[];
  pass_fail_ratio: {
    pass: number;
    warning: number;
    fail: number;
    total: number;
  };
}

interface LoomFabricItem {
  name: string;
  total: number;
  pass_count: number;
  warning_count: number;
  fail_count: number;
  pass_rate_pct: number;
  avg_defect_area_pct: number;
}

interface LoomFabricResponse {
  looms: LoomFabricItem[];
  fabrics: LoomFabricItem[];
}

export const AnalyticsPage: React.FC = () => {
  const [defects, setDefects] = useState<DefectBreakdownResponse | null>(null);
  const [trends, setTrends] = useState<TrendsResponse | null>(null);
  const [loomData, setLoomData] = useState<LoomFabricResponse | null>(null);
  const [days, setDays] = useState(30);

  useEffect(() => {
    Promise.all([
      api.get<DefectBreakdownResponse>("/analytics/defects/"),
      api.get<TrendsResponse>(`/analytics/trends/?days=${days}`),
      api.get<LoomFabricResponse>("/analytics/looms/"),
    ]).then(([dRes, tRes, lRes]) => {
      setDefects(dRes.data);
      setTrends(tRes.data);
      setLoomData(lRes.data);
    });
  }, [days]);

  const ratioData = trends
    ? [
        { name: "PASS", value: trends.pass_fail_ratio.pass, color: "#16A34A" },
        { name: "WARNING", value: trends.pass_fail_ratio.warning, color: "#D97706" },
        { name: "FAIL", value: trends.pass_fail_ratio.fail, color: "#DC2626" },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold text-zinc-900">
            Production Quality Analytics
          </h1>
          <p className="text-sm text-zinc-500 mt-0.5">
            Defect frequency distributions, pass/fail ratios, and longitudinal textile quality trends.
          </p>
        </div>

        <select
          value={days}
          onChange={(e) => setDays(Number(e.target.value))}
          className="px-3.5 py-2 rounded-xl border border-stone-300 bg-white text-xs font-semibold text-zinc-700"
        >
          <option value={7}>Last 7 Days</option>
          <option value={30}>Last 30 Days</option>
          <option value={90}>Last 90 Days</option>
        </select>
      </div>

      {/* Top Row: Defect Frequency & Pass/Fail Ratio */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="lg:col-span-2 rounded-2xl bg-white border border-stone-200 p-5">
          <h2 className="font-display font-bold text-zinc-900 text-base">
            Defect Frequency & Average Affected Area
          </h2>
          <p className="text-xs text-zinc-500 mb-4">
            Measured across all completed fabric inspections
          </p>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={defects?.categories || []} margin={{ top: 10, right: 16, left: -12, bottom: 24 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E7E5E4" vertical={false} />
                <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#52525B" }} interval={0} angle={-15} textAnchor="end" />
                <YAxis tick={{ fontSize: 11, fill: "#52525B" }} allowDecimals={false} />
                <Tooltip contentStyle={{ borderRadius: "12px", border: "1px solid #E7E5E4", fontSize: "12px" }} />
                <Bar dataKey="count" name="Inspections" radius={[6, 6, 0, 0]}>
                  {(defects?.categories || []).map((c, idx) => (
                    <Cell key={idx} fill={c.color || "#EA580C"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-2xl bg-white border border-stone-200 p-5">
          <h2 className="font-display font-bold text-zinc-900 text-base">
            Pass / Warning / Fail Ratio
          </h2>
          <p className="text-xs text-zinc-500 mb-2">
            Overall quality disposition split
          </p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={ratioData}
                  dataKey="value"
                  nameKey="name"
                  innerRadius={52}
                  outerRadius={82}
                  paddingAngle={4}
                >
                  {ratioData.map((entry, idx) => (
                    <Cell key={idx} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend verticalAlign="bottom" height={30} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Daily Quality Trend Line Chart */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="rounded-2xl bg-white border border-stone-200 p-5">
          <h2 className="font-display font-bold text-zinc-900 text-base">
            Daily Pass Rate & Defect Area Trend
          </h2>
          <p className="text-xs text-zinc-500 mb-4">Daily pass percentage vs mean defective area %</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={trends?.daily || []} margin={{ top: 8, right: 16, left: -12, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E7E5E4" />
                <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#52525B" }} />
                <YAxis tick={{ fontSize: 11, fill: "#52525B" }} />
                <Tooltip contentStyle={{ borderRadius: "12px", border: "1px solid #E7E5E4", fontSize: "12px" }} />
                <Legend />
                <Line type="monotone" dataKey="pass_rate_pct" name="Pass Rate (%)" stroke="#16A34A" strokeWidth={2.5} dot={{ r: 3 }} />
                <Line type="monotone" dataKey="avg_defect_area_pct" name="Avg Defect Area (%)" stroke="#EA580C" strokeWidth={2} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-2xl bg-white border border-stone-200 p-5">
          <h2 className="font-display font-bold text-zinc-900 text-base">
            Monthly Production Disposition
          </h2>
          <p className="text-xs text-zinc-500 mb-4">Monthly PASS, WARNING, and FAIL volume</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={trends?.monthly || []} margin={{ top: 8, right: 16, left: -12, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E7E5E4" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 11, fill: "#52525B" }} />
                <YAxis tick={{ fontSize: 11, fill: "#52525B" }} allowDecimals={false} />
                <Tooltip contentStyle={{ borderRadius: "12px", border: "1px solid #E7E5E4", fontSize: "12px" }} />
                <Legend />
                <Bar dataKey="pass_count" name="Pass" stackId="a" fill="#16A34A" />
                <Bar dataKey="warning_count" name="Warning" stackId="a" fill="#D97706" />
                <Bar dataKey="fail_count" name="Fail" stackId="a" fill="#DC2626" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Category Table */}
      <div className="rounded-2xl bg-white border border-stone-200 overflow-hidden">
        <div className="px-5 py-4 border-b border-stone-200">
          <h2 className="font-display font-bold text-zinc-900 text-base">
            Category Performance Summary
          </h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-stone-50 text-xs font-semibold uppercase text-zinc-500 border-b border-stone-200">
              <tr>
                <th className="px-5 py-3">Category</th>
                <th className="px-5 py-3">Count</th>
                <th className="px-5 py-3">Mean Confidence</th>
                <th className="px-5 py-3">Mean Defect Area</th>
                <th className="px-5 py-3">High Severity</th>
                <th className="px-5 py-3">Failed Inspections</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100">
              {(defects?.categories || []).map((c) => (
                <tr key={c.category_id}>
                  <td className="px-5 py-3 font-medium text-zinc-900 flex items-center gap-2">
                    <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: c.color }} />
                    {c.name}
                  </td>
                  <td className="px-5 py-3 font-mono-tech text-xs">{c.count}</td>
                  <td className="px-5 py-3 font-mono-tech text-xs">{c.avg_confidence_pct}%</td>
                  <td className="px-5 py-3 font-mono-tech text-xs">{c.avg_area_pct}%</td>
                  <td className="px-5 py-3 font-mono-tech text-xs">{c.high_severity_count}</td>
                  <td className="px-5 py-3 font-mono-tech text-xs">{c.fail_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Loom & Fabric Breakdown */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="rounded-2xl bg-white border border-stone-200 p-5">
          <h2 className="font-display font-bold text-zinc-900 text-base">
            Quality by Loom Machine
          </h2>
          <p className="text-xs text-zinc-500 mb-4">Pass vs Warning vs Fail counts per loom</p>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={loomData?.looms || []} margin={{ top: 8, right: 16, left: -12, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E7E5E4" vertical={false} />
                <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#52525B" }} />
                <YAxis tick={{ fontSize: 11, fill: "#52525B" }} allowDecimals={false} />
                <Tooltip />
                <Legend />
                <Bar dataKey="pass_count" name="Pass" stackId="loom" fill="#16A34A" />
                <Bar dataKey="warning_count" name="Warning" stackId="loom" fill="#D97706" />
                <Bar dataKey="fail_count" name="Fail" stackId="loom" fill="#DC2626" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-2xl bg-white border border-stone-200 overflow-hidden">
          <div className="px-5 py-4 border-b border-stone-200">
            <h2 className="font-display font-bold text-zinc-900 text-base">
              Fabric Type Quality Breakdown
            </h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-stone-50 text-xs font-semibold uppercase text-zinc-500 border-b border-stone-200">
                <tr>
                  <th className="px-4 py-2.5">Fabric Type</th>
                  <th className="px-4 py-2.5">Total</th>
                  <th className="px-4 py-2.5">Pass Rate</th>
                  <th className="px-4 py-2.5">Mean Area</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                {(loomData?.fabrics || []).map((f) => (
                  <tr key={f.name}>
                    <td className="px-4 py-2.5 font-medium text-zinc-900">{f.name}</td>
                    <td className="px-4 py-2.5 font-mono-tech text-xs">{f.total}</td>
                    <td className="px-4 py-2.5 font-mono-tech text-xs text-emerald-700">{f.pass_rate_pct}%</td>
                    <td className="px-4 py-2.5 font-mono-tech text-xs">{f.avg_defect_area_pct}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
};
