import React from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  CheckCircle2,
  Cpu,
  FileBarChart2,
  Layers,
  ScanLine,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";

const PIPELINE_STEPS = [
  {
    step: "01",
    title: "Optical Ingestion & CLAHE",
    desc: "Validates textile swatches, detects duplicates via perceptual hashing, and normalizes warp/weft illumination.",
    icon: ScanLine,
  },
  {
    step: "02",
    title: "Multi-Model Classification",
    desc: "Evaluates fabric patches locally with Baseline CNN, ResNet50, and EfficientNet-B0 with full confidence rankings.",
    icon: Cpu,
  },
  {
    step: "03",
    title: "Pixel & Box Localization",
    desc: "Pinpoints broken yarns, holes, oil spots, and stains using U-Net pixel masks, TinyYOLO boxes, and Gabor-FFT saliency.",
    icon: Layers,
  },
  {
    step: "04",
    title: "Severity & PDF Reporting",
    desc: "Computes affected area %, classifies PASS / WARNING / FAIL against mill thresholds, and exports audit-ready PDFs.",
    icon: FileBarChart2,
  },
];

export const LandingPage: React.FC = () => {
  const { user } = useAuth();

  return (
    <div className="min-h-screen bg-stone-50 text-zinc-900 overflow-x-hidden">
      {/* Top Navbar */}
      <header className="sticky top-0 z-40 bg-white/85 backdrop-blur-md border-b border-stone-200/80">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-orange-600 to-amber-600 flex items-center justify-center text-white shadow-sm">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <div>
              <span className="font-display font-bold text-lg tracking-tight text-zinc-900">
                TexVision AI
              </span>
              <span className="hidden sm:inline-block ml-2 text-[11px] font-semibold uppercase tracking-wider px-2 py-0.5 rounded-full bg-orange-50 text-orange-700 border border-orange-200">
                Local CV Platform
              </span>
            </div>
          </Link>

          <nav className="hidden md:flex items-center gap-7 text-sm font-medium text-zinc-600">
            <a href="#pipeline" className="hover:text-zinc-900 transition">
              Inspection Pipeline
            </a>
            <a href="#models" className="hover:text-zinc-900 transition">
              Vision Models
            </a>
            <a href="#quality" className="hover:text-zinc-900 transition">
              Quality Control
            </a>
          </nav>

          <div className="flex items-center gap-3">
            {user ? (
              <Link
                to="/dashboard"
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-orange-600 hover:bg-orange-700 text-white text-sm font-semibold shadow-sm transition"
              >
                Open Workspace <ArrowRight className="w-4 h-4" />
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="px-4 py-2 rounded-xl text-sm font-semibold text-zinc-700 hover:bg-stone-100 transition"
                >
                  Sign In
                </Link>
                <Link
                  to="/register"
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-zinc-900 hover:bg-zinc-800 text-white text-sm font-semibold shadow-sm transition"
                >
                  Get Started <ArrowRight className="w-4 h-4" />
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero Section with Subtle Textile Background Image & Animated Optical Scanner */}
      <section className="relative overflow-hidden border-b border-stone-200">
        {/* Background Textile Weave Image */}
        <div
          className="absolute inset-0 bg-cover bg-center opacity-35 scale-105"
          style={{ backgroundImage: "url('/images/landing-texture-bg.jpg')" }}
          aria-hidden="true"
        />
        <div
          className="absolute inset-0 bg-gradient-to-b from-stone-50/85 via-stone-50/75 to-stone-50"
          aria-hidden="true"
        />

        <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 lg:py-24 grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">
          {/* Left Hero Copy */}
          <div className="lg:col-span-6 space-y-6 animate-fade-up">
            <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-white/90 border border-stone-200 shadow-2xs text-xs font-semibold text-zinc-700">
              <span className="relative flex h-2.5 w-2.5">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-500 opacity-75" />
                <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-emerald-600" />
              </span>
              Zero-Cloud Local PyTorch & OpenCV Inference
            </div>

            <h1 className="font-display text-4xl sm:text-5xl lg:text-[54px] font-extrabold tracking-tight text-zinc-900 leading-[1.08]">
              Precision{" "}
              <span className="text-orange-600">Computer Vision</span>{" "}
              for Industrial Textile Inspection
            </h1>

            <p className="text-base sm:text-lg text-zinc-600 leading-relaxed max-w-xl">
              Replace inconsistent manual fabric checks with automated defect
              detection, pixel-level localization, configurable severity scoring,
              and traceable PDF & CSV quality reports—trained and evaluated on
              real AITEX textile imagery.
            </p>

            <div className="flex flex-wrap items-center gap-3.5 pt-2">
              <Link
                to={user ? "/inspect" : "/login"}
                className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-orange-600 hover:bg-orange-700 text-white text-sm font-semibold shadow-md shadow-orange-600/20 transition hover:-translate-y-0.5"
              >
                <ScanLine className="w-4 h-4" />
                {user ? "Inspect Fabric Swatch" : "Launch Inspection Console"}
              </Link>
              <Link
                to={user ? "/models" : "/register"}
                className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-white hover:bg-stone-100 text-zinc-800 border border-stone-300 text-sm font-semibold transition"
              >
                {user ? "Compare Model Metrics" : "Create Inspector Account"}
              </Link>
            </div>

            <div className="grid grid-cols-3 gap-4 pt-4 border-t border-stone-200/80 max-w-lg">
              <div>
                <div className="font-display font-bold text-2xl text-zinc-900">5</div>
                <div className="text-xs text-zinc-500 font-medium">Local PyTorch Models</div>
              </div>
              <div>
                <div className="font-display font-bold text-2xl text-emerald-700">PASS/FAIL</div>
                <div className="text-xs text-zinc-500 font-medium">Explainable Thresholds</div>
              </div>
              <div>
                <div className="font-display font-bold text-2xl text-orange-600">PDF & CSV</div>
                <div className="text-xs text-zinc-500 font-medium">Audit-Ready Exports</div>
              </div>
            </div>
          </div>

          {/* Right Animated Optical Scanner Card */}
          <div className="lg:col-span-6 animate-fade-up-delay-1">
            <div className="relative rounded-2xl bg-white p-3 border border-stone-200/90 shadow-xl shadow-stone-900/10">
              <div className="relative rounded-xl overflow-hidden bg-zinc-900 aspect-[16/11]">
                <img
                  src="/images/hero-textile-loom.jpg"
                  alt="Industrial textile optical camera scanning woven fabric"
                  className="w-full h-full object-cover"
                />

                {/* Animated Optical Scan Beam */}
                <div className="animate-scan-sweep absolute left-0 right-0 h-0.5 bg-gradient-to-r from-transparent via-orange-400 to-transparent shadow-[0_0_16px_4px_rgba(249,115,22,0.55)] pointer-events-none" />

                {/* Simulated Optical Bounding Box Annotation */}
                <div className="absolute top-[36%] left-[28%] w-32 h-20 rounded-md border-2 border-orange-500 bg-orange-500/10 backdrop-blur-[1px] animate-float-subtle pointer-events-none">
                  <div className="absolute -top-6 left-0 px-2 py-0.5 rounded bg-zinc-900/90 text-white text-[10px] font-mono-tech whitespace-nowrap border border-orange-500/60">
                    Broken Yarn · 94.2%
                  </div>
                </div>

                {/* Top Status Pill */}
                <div className="absolute top-3 left-3 right-3 flex items-center justify-between pointer-events-none">
                  <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-zinc-900/80 backdrop-blur-md text-white text-xs font-mono-tech">
                    <Activity className="w-3.5 h-3.5 text-orange-400" />
                    LOOM-02 · OPTICAL FEED
                  </span>
                  <span className="px-2.5 py-1 rounded-lg bg-emerald-600/90 text-white text-xs font-semibold">
                    Local Inference Ready
                  </span>
                </div>
              </div>

              {/* Bottom Telemetry Bar */}
              <div className="mt-3 px-2 py-1.5 flex flex-wrap items-center justify-between gap-2 text-xs text-zinc-600">
                <div className="flex items-center gap-2 font-medium">
                  <Sparkles className="w-4 h-4 text-orange-600" />
                  <span>ResNet50 + U-Net Segmentation + Gabor Saliency</span>
                </div>
                <span className="font-mono-tech text-[11px] text-zinc-500">
                  AITEX Fabric Database Verified
                </span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Pipeline Section */}
      <section id="pipeline" className="py-20 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="max-w-2xl mb-12">
          <span className="text-xs font-bold uppercase tracking-widest text-orange-600">
            End-to-End Architecture
          </span>
          <h2 className="font-display text-3xl font-bold text-zinc-900 mt-2">
            From Raw Fabric Swatch to Explainable Quality Decision
          </h2>
          <p className="text-zinc-600 mt-3 text-sm sm:text-base">
            Every inspection executes a deterministic computer-vision pipeline on
            your own hardware—never relying on external paid AI APIs.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
          {PIPELINE_STEPS.map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.step}
                className="group rounded-2xl bg-white border border-stone-200 p-6 hover:border-orange-300 hover:shadow-md transition-all"
              >
                <div className="flex items-center justify-between mb-4">
                  <div className="w-11 h-11 rounded-xl bg-orange-50 text-orange-600 flex items-center justify-center group-hover:bg-orange-600 group-hover:text-white transition">
                    <Icon className="w-5 h-5" />
                  </div>
                  <span className="font-mono-tech text-xs font-semibold text-zinc-400">
                    STEP {item.step}
                  </span>
                </div>
                <h3 className="font-display font-bold text-zinc-900 text-base">
                  {item.title}
                </h3>
                <p className="text-sm text-zinc-600 mt-2 leading-relaxed">
                  {item.desc}
                </p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Macro Fabric Showcase & Capabilities */}
      <section id="models" className="py-16 bg-white border-y border-stone-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">
          <div className="lg:col-span-5">
            <div className="relative rounded-2xl overflow-hidden border border-stone-200 shadow-lg">
              <img
                src="/images/fabric-macro-inspect.jpg"
                alt="Macro woven cotton and linen warp weft inspection"
                className="w-full h-80 object-cover"
              />
              <div className="absolute inset-x-0 bottom-0 p-4 bg-gradient-to-t from-zinc-950/85 via-zinc-950/40 to-transparent text-white">
                <div className="text-xs font-mono-tech text-orange-300">
                  MACRO WEAVE ANALYSIS · 256×256 PATCHES
                </div>
                <div className="text-sm font-semibold mt-0.5">
                  Captures broken picks, holes, oil spots, slubs & stains
                </div>
              </div>
            </div>
          </div>

          <div id="quality" className="lg:col-span-7 space-y-6">
            <span className="text-xs font-bold uppercase tracking-widest text-emerald-700">
              Benchmarked Deep Learning Suite
            </span>
            <h2 className="font-display text-3xl font-bold text-zinc-900">
              Honest Model Benchmarking & Configurable Mill Rules
            </h2>
            <p className="text-zinc-600 text-sm sm:text-base leading-relaxed">
              Train and compare Baseline CNN, ResNet50, EfficientNet-B0, TinyYOLO
              object detection, and U-Net segmentation on strictly isolated
              train/validation/test splits. Review real held-out Accuracy, F1,
              ROC-AUC, mAP@0.5, and IoU before activating a model for production.
            </p>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              {[
                "Stratified split & SHA-256/dHash deduplication",
                "Interactive Original vs Annotated comparison slider",
                "Configurable LOW / MEDIUM / HIGH severity rules",
                "Role-based access for Admin, Inspector & Manager",
              ].map((point) => (
                <div
                  key={point}
                  className="flex items-start gap-2.5 p-3 rounded-xl bg-stone-50 border border-stone-200/80"
                >
                  <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
                  <span className="text-sm text-zinc-700 font-medium">{point}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Footer CTA */}
      <footer className="py-12 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-center justify-between gap-4 text-sm text-zinc-500">
        <div className="flex items-center gap-2 font-semibold text-zinc-800">
          <ShieldCheck className="w-4 h-4 text-orange-600" />
          TexVision AI — Automated Textile Quality Inspection Platform
        </div>
        <div className="flex items-center gap-5">
          <Link to="/login" className="hover:text-zinc-900 font-medium">
            Sign In
          </Link>
          <Link to="/register" className="hover:text-zinc-900 font-medium">
            Register
          </Link>
          <a href="/api/docs/" target="_blank" rel="noreferrer" className="hover:text-zinc-900 font-medium">
            API Docs
          </a>
        </div>
      </footer>
    </div>
  );
};
