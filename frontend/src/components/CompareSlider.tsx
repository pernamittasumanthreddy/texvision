import React, { useState } from "react";
import { Columns2, Layers, SlidersHorizontal } from "lucide-react";

interface CompareSliderProps {
  originalUrl: string | null;
  annotatedUrl: string | null;
  maskUrl?: string | null;
}

export const ImageComparisonViewer: React.FC<CompareSliderProps> = ({
  originalUrl,
  annotatedUrl,
  maskUrl,
}) => {
  const [mode, setMode] = useState<"side" | "slider" | "mask">("side");
  const [splitPct, setSplitPct] = useState(50);

  if (!originalUrl) {
    return (
      <div className="rounded-xl border border-stone-200 bg-stone-100 p-8 text-center text-sm text-zinc-500">
        Image preview unavailable.
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="inline-flex rounded-lg border border-stone-200 bg-stone-100 p-1">
          <button
            type="button"
            onClick={() => setMode("side")}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition ${
              mode === "side"
                ? "bg-white text-zinc-900 shadow-xs"
                : "text-zinc-600 hover:text-zinc-900"
            }`}
          >
            <Columns2 className="w-3.5 h-3.5" /> Side-by-Side
          </button>
          <button
            type="button"
            onClick={() => setMode("slider")}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition ${
              mode === "slider"
                ? "bg-white text-zinc-900 shadow-xs"
                : "text-zinc-600 hover:text-zinc-900"
            }`}
          >
            <SlidersHorizontal className="w-3.5 h-3.5" /> Split Overlay
          </button>
          {maskUrl && (
            <button
              type="button"
              onClick={() => setMode("mask")}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition ${
                mode === "mask"
                  ? "bg-white text-zinc-900 shadow-xs"
                  : "text-zinc-600 hover:text-zinc-900"
              }`}
            >
              <Layers className="w-3.5 h-3.5" /> Pixel Mask
            </button>
          )}
        </div>
        {mode === "slider" && (
          <div className="flex items-center gap-2 text-xs text-zinc-600">
            <span>Original</span>
            <input
              type="range"
              min={5}
              max={95}
              value={splitPct}
              onChange={(e) => setSplitPct(Number(e.target.value))}
              className="accent-orange-600 w-28"
            />
            <span>Annotated ({splitPct}%)</span>
          </div>
        )}
      </div>

      {mode === "side" && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="rounded-xl border border-stone-200 bg-white overflow-hidden">
            <div className="px-3.5 py-2 border-b border-stone-100 bg-stone-50/70 text-xs font-semibold text-zinc-700">
              1. Original Textile Image
            </div>
            <div className="p-3 bg-stone-50 flex items-center justify-center min-h-[260px]">
              <img
                src={originalUrl}
                alt="Original textile swatch"
                className="max-h-80 w-auto rounded-lg object-contain border border-stone-200"
              />
            </div>
          </div>
          <div className="rounded-xl border border-stone-200 bg-white overflow-hidden">
            <div className="px-3.5 py-2 border-b border-stone-100 bg-orange-50/60 text-xs font-semibold text-orange-900">
              2. Annotated Defect Localization
            </div>
            <div className="p-3 bg-stone-50 flex items-center justify-center min-h-[260px]">
              <img
                src={annotatedUrl || originalUrl}
                alt="Annotated defect detection"
                className="max-h-80 w-auto rounded-lg object-contain border border-stone-200"
              />
            </div>
          </div>
        </div>
      )}

      {mode === "slider" && (
        <div className="relative rounded-xl border border-stone-200 bg-stone-900 overflow-hidden select-none">
          <div className="relative w-full max-h-[420px] flex items-center justify-center overflow-hidden">
            <img
              src={annotatedUrl || originalUrl}
              alt="Annotated overlay"
              className="w-full max-h-[420px] object-contain"
            />
            <div
              className="absolute inset-0 overflow-hidden"
              style={{ clipPath: `inset(0 ${100 - splitPct}% 0 0)` }}
            >
              <img
                src={originalUrl}
                alt="Original comparison"
                className="w-full h-full max-h-[420px] object-contain"
              />
            </div>
            <div
              className="absolute top-0 bottom-0 w-0.5 bg-orange-500 shadow-lg pointer-events-none"
              style={{ left: `${splitPct}%` }}
            >
              <div className="absolute top-1/2 -translate-x-1/2 -translate-y-1/2 bg-orange-600 text-white text-[10px] font-bold px-1.5 py-1 rounded-full shadow">
                ↔
              </div>
            </div>
          </div>
          <div className="flex justify-between px-4 py-2 bg-zinc-900/90 text-xs text-stone-200">
            <span>Left: Original Swatch</span>
            <span>Right: AI Defect Overlay</span>
          </div>
        </div>
      )}

      {mode === "mask" && maskUrl && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="rounded-xl border border-stone-200 bg-white overflow-hidden">
            <div className="px-3.5 py-2 border-b border-stone-100 bg-stone-50 text-xs font-semibold text-zinc-700">
              Annotated Defect Regions
            </div>
            <div className="p-3 bg-stone-50 flex items-center justify-center min-h-[260px]">
              <img
                src={annotatedUrl || originalUrl}
                alt="Annotated"
                className="max-h-80 w-auto rounded-lg object-contain border border-stone-200"
              />
            </div>
          </div>
          <div className="rounded-xl border border-stone-200 bg-white overflow-hidden">
            <div className="px-3.5 py-2 border-b border-stone-100 bg-zinc-900 text-xs font-semibold text-white">
              Pixel-Level Segmentation Mask
            </div>
            <div className="p-3 bg-zinc-950 flex items-center justify-center min-h-[260px]">
              <img
                src={maskUrl}
                alt="Segmentation mask"
                className="max-h-80 w-auto rounded-lg object-contain"
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
