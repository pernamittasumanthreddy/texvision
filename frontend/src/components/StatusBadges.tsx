import React from "react";
import { AlertTriangle, CheckCircle2, Clock, XCircle } from "lucide-react";

export const QualityStatusBadge: React.FC<{ status: string; size?: "sm" | "md" }> = ({
  status,
  size = "sm",
}) => {
  const s = status.toUpperCase();
  const base =
    size === "md"
      ? "inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold tracking-wide"
      : "inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold";

  if (s === "PASS") {
    return (
      <span className={`${base} bg-emerald-50 text-emerald-700 border border-emerald-200`}>
        <CheckCircle2 className="w-3.5 h-3.5" /> PASS
      </span>
    );
  }
  if (s === "WARNING") {
    return (
      <span className={`${base} bg-amber-50 text-amber-800 border border-amber-200`}>
        <AlertTriangle className="w-3.5 h-3.5" /> WARNING
      </span>
    );
  }
  if (s === "FAIL") {
    return (
      <span className={`${base} bg-rose-50 text-rose-700 border border-rose-200`}>
        <XCircle className="w-3.5 h-3.5" /> FAIL
      </span>
    );
  }
  return (
    <span className={`${base} bg-stone-100 text-stone-600 border border-stone-200`}>
      <Clock className="w-3.5 h-3.5" /> {s}
    </span>
  );
};

export const SeverityBadge: React.FC<{ severity: string }> = ({ severity }) => {
  const s = severity.toUpperCase();
  const styles: Record<string, string> = {
    NONE: "bg-emerald-50 text-emerald-700 border-emerald-200",
    LOW: "bg-lime-50 text-lime-800 border-lime-200",
    MEDIUM: "bg-orange-50 text-orange-800 border-orange-200",
    HIGH: "bg-rose-50 text-rose-800 border-rose-200",
  };
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-md text-xs font-medium border ${
        styles[s] || "bg-stone-100 text-stone-700 border-stone-200"
      }`}
    >
      {s}
    </span>
  );
};
