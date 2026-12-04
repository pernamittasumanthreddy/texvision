import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Cpu, Download, Gauge, Play, Sparkles } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useAuth } from "../context/AuthContext";
import { api, extractErrorMessage } from "../services/api";
import type {
  FabricDatasetItem,
  ModelVersionItem,
  PaginatedResponse,
  TrainingExperimentItem,
} from "../types";

export const ModelsPage: React.FC = () => {
  const { user } = useAuth();
  const isAdmin = user?.role_code === "ADMIN";

  const [models, setModels] = useState<ModelVersionItem[]>([]);
  const [experiments, setExperiments] = useState<TrainingExperimentItem[]>([]);
  const [datasets, setDatasets] = useState<FabricDatasetItem[]>([]);
  const [selectedModel, setSelectedModel] = useState<ModelVersionItem | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [showTrain, setShowTrain] = useState(false);
  const [benchmark, setBenchmark] = useState<{
    model_id: number;
    file_size_mb: number;
    mean_ms: number;
    p50_ms: number;
    p95_ms: number;
    throughput_fps: number;
    max_abs_diff: number;
  } | null>(null);

  const [trainForm, setTrainForm] = useState({
    dataset_id: "",
    architecture: "CNN",
    version_tag: "v1.1.0",
    epochs: 5,
    batch_size: 16,
    learning_rate: 0.001,
    random_seed: 42,
    activate: false,
  });

  const loadData = useCallback(async () => {
    const [evRes, dsRes] = await Promise.all([
      api.get<{ models: ModelVersionItem[]; experiments: TrainingExperimentItem[] }>(
        "/models/evaluation/"
      ),
      api.get<PaginatedResponse<FabricDatasetItem>>("/datasets/"),
    ]);
    setModels(evRes.data.models);
    setExperiments(evRes.data.experiments);
    setDatasets(dsRes.data.results);
    if (dsRes.data.results.length > 0 && !trainForm.dataset_id) {
      setTrainForm((f) => ({ ...f, dataset_id: String(dsRes.data.results[0].id) }));
    }
    if (evRes.data.models.length > 0 && !selectedModel) {
      setSelectedModel(
        evRes.data.models.find((m) => m.is_active) || evRes.data.models[0]
      );
    }
  }, [selectedModel, trainForm.dataset_id]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleActivate = async (modelId: number) => {
    setBusy(true);
    setError("");
    try {
      await api.post(`/models/${modelId}/activate/`);
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleTrain = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.post("/models/train/", {
        ...trainForm,
        dataset_id: Number(trainForm.dataset_id),
      });
      setShowTrain(false);
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleBenchmarkExport = async (modelId: number) => {
    setBusy(true);
    setError("");
    try {
      const res = await api.post(`/models/${modelId}/benchmark/`);
      setBenchmark(res.data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleDownloadTorchScript = async (m: ModelVersionItem) => {
    const res = await api.get(`/models/${m.id}/download-torchscript/`, { responseType: "blob" });
    const url = URL.createObjectURL(res.data);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${m.architecture.toLowerCase()}_${m.version_tag}.ts`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const comparisonData = models
    .filter((m) => m.accuracy !== null)
    .map((m) => ({
      name: m.architecture,
      Accuracy: Number(((m.accuracy || 0) * 100).toFixed(1)),
      Precision: Number(((m.precision || 0) * 100).toFixed(1)),
      Recall: Number(((m.recall || 0) * 100).toFixed(1)),
      F1: Number(((m.f1_score || 0) * 100).toFixed(1)),
    }));

  const selectedExp = experiments.find((e) => e.model_version === selectedModel?.id);
  const curveData = selectedExp
    ? selectedExp.train_loss_history.map((trLoss, i) => ({
        epoch: `E${i + 1}`,
        train_loss: trLoss,
        val_loss: selectedExp.val_loss_history[i] ?? null,
        val_acc: selectedExp.val_acc_history[i]
          ? Number((selectedExp.val_acc_history[i] * 100).toFixed(1))
          : null,
      }))
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold text-zinc-900">
            Model Management & Evaluation
          </h1>
          <p className="text-sm text-zinc-500 mt-0.5">
            Compare held-out test metrics across CNN, ResNet50, EfficientNet-B0, TinyYOLO, and U-Net.
          </p>
        </div>

        {isAdmin && (
          <button
            type="button"
            onClick={() => setShowTrain((v) => !v)}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-orange-600 hover:bg-orange-700 text-white text-xs font-semibold shadow-xs transition"
          >
            <Play className="w-4 h-4" /> Train New Experiment
          </button>
        )}
      </div>

      {error && (
        <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-xs font-medium text-rose-700">
          {error}
        </div>
      )}

      {showTrain && isAdmin && (
        <form
          onSubmit={handleTrain}
          className="rounded-2xl bg-white border border-stone-200 p-6 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4"
        >
          <div>
            <label className="block text-xs font-semibold text-zinc-700 mb-1">Dataset</label>
            <select
              required
              value={trainForm.dataset_id}
              onChange={(e) => setTrainForm({ ...trainForm, dataset_id: e.target.value })}
              className="w-full px-3 py-2 rounded-xl border border-stone-300 text-sm bg-white"
            >
              {datasets.map((ds) => (
                <option key={ds.id} value={ds.id}>
                  {ds.name} ({ds.version})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-zinc-700 mb-1">Architecture</label>
            <select
              value={trainForm.architecture}
              onChange={(e) => setTrainForm({ ...trainForm, architecture: e.target.value })}
              className="w-full px-3 py-2 rounded-xl border border-stone-300 text-sm bg-white"
            >
              <option value="CNN">Baseline CNN</option>
              <option value="RESNET50">ResNet50</option>
              <option value="EFFICIENTNET_B0">EfficientNet-B0</option>
              <option value="YOLO">TinyYOLO Detector</option>
              <option value="UNET">U-Net Segmenter</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-zinc-700 mb-1">Version Tag</label>
            <input
              type="text"
              required
              value={trainForm.version_tag}
              onChange={(e) => setTrainForm({ ...trainForm, version_tag: e.target.value })}
              className="w-full px-3 py-2 rounded-xl border border-stone-300 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-zinc-700 mb-1">Epochs</label>
            <input
              type="number"
              min={1}
              max={50}
              value={trainForm.epochs}
              onChange={(e) => setTrainForm({ ...trainForm, epochs: Number(e.target.value) })}
              className="w-full px-3 py-2 rounded-xl border border-stone-300 text-sm"
            />
          </div>
          <div className="sm:col-span-2 lg:col-span-4 flex items-center justify-between pt-2">
            <label className="inline-flex items-center gap-2 text-xs font-medium text-zinc-700">
              <input
                type="checkbox"
                checked={trainForm.activate}
                onChange={(e) => setTrainForm({ ...trainForm, activate: e.target.checked })}
                className="accent-orange-600"
              />
              Activate model automatically if training succeeds
            </label>
            <button
              type="submit"
              disabled={busy}
              className="px-5 py-2.5 rounded-xl bg-zinc-900 hover:bg-zinc-800 disabled:opacity-50 text-white text-xs font-semibold"
            >
              {busy ? "Training & Evaluating..." : "Start Reproducible Run"}
            </button>
          </div>
        </form>
      )}

      {/* Registered Model Comparison Table */}
      <div className="rounded-2xl bg-white border border-stone-200 overflow-hidden">
        <div className="px-5 py-4 border-b border-stone-200 flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-display font-bold text-zinc-900 text-base">
            Measured Held-Out Test Performance
          </h2>
          {selectedModel && (
            <button
              type="button"
              disabled={busy}
              onClick={() => handleBenchmarkExport(selectedModel.id)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-stone-300 bg-stone-50 hover:bg-orange-50 hover:border-orange-300 text-xs font-semibold text-zinc-800 transition"
            >
              <Gauge className="w-3.5 h-3.5 text-orange-600" />
              {busy ? "Benchmarking..." : `Export TorchScript & Benchmark (${selectedModel.architecture})`}
            </button>
          )}
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-stone-50 text-xs font-semibold uppercase text-zinc-500 border-b border-stone-200">
              <tr>
                <th className="px-4 py-3">Model</th>
                <th className="px-4 py-3">Arch / Ver</th>
                <th className="px-4 py-3">Accuracy</th>
                <th className="px-4 py-3">Precision</th>
                <th className="px-4 py-3">Recall</th>
                <th className="px-4 py-3">F1-Score</th>
                <th className="px-4 py-3">ROC-AUC</th>
                <th className="px-4 py-3">mAP@0.5 / IoU</th>
                <th className="px-4 py-3">Latency</th>
                <th className="px-4 py-3 text-right">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100">
              {models.map((m) => (
                <tr
                  key={m.id}
                  onClick={() => setSelectedModel(m)}
                  className={`cursor-pointer transition ${
                    selectedModel?.id === m.id ? "bg-orange-50/50" : "hover:bg-stone-50/80"
                  }`}
                >
                  <td className="px-4 py-3 font-semibold text-zinc-900">{m.name}</td>
                  <td className="px-4 py-3 font-mono-tech text-xs text-zinc-600">
                    {m.architecture} · {m.version_tag}
                  </td>
                  <td className="px-4 py-3 font-mono-tech text-xs">
                    {m.accuracy !== null ? `${(m.accuracy * 100).toFixed(1)}%` : "—"}
                  </td>
                  <td className="px-4 py-3 font-mono-tech text-xs">
                    {m.precision !== null ? `${(m.precision * 100).toFixed(1)}%` : "—"}
                  </td>
                  <td className="px-4 py-3 font-mono-tech text-xs">
                    {m.recall !== null ? `${(m.recall * 100).toFixed(1)}%` : "—"}
                  </td>
                  <td className="px-4 py-3 font-mono-tech text-xs font-semibold text-orange-700">
                    {m.f1_score !== null ? `${(m.f1_score * 100).toFixed(1)}%` : "—"}
                  </td>
                  <td className="px-4 py-3 font-mono-tech text-xs">
                    {m.roc_auc !== null ? m.roc_auc.toFixed(3) : "—"}
                  </td>
                  <td className="px-4 py-3 font-mono-tech text-xs">
                    {m.map_50 !== null
                      ? `mAP ${m.map_50.toFixed(3)}`
                      : m.iou_score !== null
                      ? `IoU ${m.iou_score.toFixed(3)}`
                      : "—"}
                  </td>
                  <td className="px-4 py-3 font-mono-tech text-xs">
                    {m.avg_inference_ms !== null ? `${m.avg_inference_ms.toFixed(1)} ms` : "—"}
                  </td>
                  <td className="px-4 py-3 text-right" onClick={(e) => e.stopPropagation()}>
                    {m.is_active ? (
                      <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 text-xs font-semibold">
                        <CheckCircle2 className="w-3.5 h-3.5" /> Active
                      </span>
                    ) : isAdmin ? (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => handleActivate(m.id)}
                        className="px-3 py-1 rounded-lg bg-zinc-900 hover:bg-orange-600 text-white text-xs font-semibold transition"
                      >
                        Activate
                      </button>
                    ) : (
                      <span className="text-xs text-zinc-400">Standby</span>
                    )}
                  </td>
                </tr>
              ))}
              {models.length === 0 && (
                <tr>
                  <td colSpan={10} className="px-4 py-8 text-center text-sm text-zinc-400">
                    No trained models registered yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Benchmark Result Card */}
      {benchmark && selectedModel && benchmark.model_id === selectedModel.id && (
        <div className="rounded-2xl bg-white border border-emerald-200 p-5 flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="text-xs font-bold uppercase tracking-wider text-emerald-700">
              TorchScript Trace & Latency Benchmark ({selectedModel.architecture})
            </div>
            <div className="text-xs text-zinc-600 flex flex-wrap gap-4 font-mono-tech">
              <span>Mean: {benchmark.mean_ms} ms</span>
              <span>P50: {benchmark.p50_ms} ms</span>
              <span>P95: {benchmark.p95_ms} ms</span>
              <span>Throughput: {benchmark.throughput_fps} img/s</span>
              <span>Size: {benchmark.file_size_mb} MB</span>
              <span>Parity Δ: {benchmark.max_abs_diff}</span>
            </div>
          </div>
          <button
            type="button"
            onClick={() => handleDownloadTorchScript(selectedModel)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-semibold"
          >
            <Download className="w-3.5 h-3.5" /> Download .ts Archive
          </button>
        </div>
      )}

      {/* Charts: Model Comparison & Selected Training Curve */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="rounded-2xl bg-white border border-stone-200 p-5">
          <h2 className="font-display font-bold text-zinc-900 text-base mb-1">
            Classification Benchmark Comparison
          </h2>
          <p className="text-xs text-zinc-500 mb-4">Held-out test Accuracy, Precision, Recall & F1 (%)</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={comparisonData} margin={{ top: 8, right: 16, left: -12, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E7E5E4" vertical={false} />
                <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#52525B" }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "#52525B" }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="Accuracy" fill="#EA580C" radius={[4, 4, 0, 0]} />
                <Bar dataKey="F1" fill="#16A34A" radius={[4, 4, 0, 0]} />
                <Bar dataKey="Precision" fill="#D97706" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-2xl bg-white border border-stone-200 p-5">
          <h2 className="font-display font-bold text-zinc-900 text-base mb-1">
            Training History — {selectedModel ? `${selectedModel.name}` : "Select a Model"}
          </h2>
          <p className="text-xs text-zinc-500 mb-4">
            Train & Validation Loss per epoch
          </p>
          <div className="h-64">
            {curveData.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={curveData} margin={{ top: 8, right: 16, left: -12, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E7E5E4" />
                  <XAxis dataKey="epoch" tick={{ fontSize: 11, fill: "#52525B" }} />
                  <YAxis tick={{ fontSize: 11, fill: "#52525B" }} />
                  <Tooltip />
                  <Legend />
                  <Line type="monotone" dataKey="train_loss" name="Train Loss" stroke="#EA580C" strokeWidth={2} />
                  <Line type="monotone" dataKey="val_loss" name="Val Loss" stroke="#18181B" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-sm text-zinc-400">
                <Cpu className="w-4 h-4 mr-2" /> Click a model row above to inspect its training history.
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Confusion Matrix */}
      {selectedModel && selectedModel.confusion_matrix?.length > 0 && (
        <div className="rounded-2xl bg-white border border-stone-200 p-5">
          <div className="flex items-center gap-2 mb-3">
            <Sparkles className="w-4 h-4 text-orange-600" />
            <h2 className="font-display font-bold text-zinc-900 text-base">
              Held-Out Test Confusion Matrix — {selectedModel.name}
            </h2>
          </div>
          <div className="overflow-x-auto">
            <table className="text-xs border-collapse">
              <thead>
                <tr>
                  <th className="p-2 text-left text-zinc-500">True \ Pred</th>
                  {selectedModel.class_names.map((cn) => (
                    <th key={cn} className="p-2 font-semibold text-zinc-700 text-center max-w-[90px] truncate">
                      {cn}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {selectedModel.confusion_matrix.map((row, rIdx) => (
                  <tr key={rIdx}>
                    <td className="p-2 font-semibold text-zinc-700 whitespace-nowrap">
                      {selectedModel.class_names[rIdx]}
                    </td>
                    {row.map((val, cIdx) => (
                      <td
                        key={cIdx}
                        className={`p-2 text-center font-mono-tech border border-stone-200 ${
                          rIdx === cIdx && val > 0
                            ? "bg-emerald-100 text-emerald-900 font-bold"
                            : val > 0
                            ? "bg-orange-50 text-orange-900"
                            : "bg-white text-zinc-400"
                        }`}
                      >
                        {val}
                      </td>
                    ))}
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
