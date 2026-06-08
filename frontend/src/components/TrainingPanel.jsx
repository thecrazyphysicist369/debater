import { useEffect, useRef, useState } from "react";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from "recharts";
import { Square, X, Activity, AlertCircle, CheckCircle2 } from "lucide-react";
import AudioPlayer from "./AudioPlayer";
import { getTrainingStatus, stopTraining } from "../api/client";

const TERMINAL = new Set(["done", "stopped", "error"]);

function fmt(v, digits = 4) {
  if (v == null || Number.isNaN(v)) return "—";
  return Number(v).toFixed(digits);
}

function ParamGrid({ params }) {
  const entries = Object.entries(params || {});
  if (!entries.length) return null;
  return (
    <div className="grid grid-cols-2 md:grid-cols-3 gap-x-4 gap-y-1 text-xs">
      {entries.map(([k, v]) => (
        <div key={k} className="flex justify-between gap-2">
          <span style={{ color: "var(--color-text-muted)" }}>{k}</span>
          <span style={{ color: "var(--color-text-primary)" }}>
            {typeof v === "number" ? fmt(v, 3) : String(v)}
          </span>
        </div>
      ))}
    </div>
  );
}

export default function TrainingPanel({ jobId, onClose, onComplete }) {
  const [status, setStatus] = useState(null);
  const [stopping, setStopping] = useState(false);
  const completedRef = useRef(false);

  useEffect(() => {
    if (!jobId) return undefined;
    let timer = null;
    let cancelled = false;

    async function poll() {
      try {
        const s = await getTrainingStatus(jobId);
        if (cancelled) return;
        setStatus(s);
        if (TERMINAL.has(s.state)) {
          if (!completedRef.current) {
            completedRef.current = true;
            onComplete?.(s);
          }
          return; // stop polling
        }
      } catch {
        /* transient; keep polling */
      }
      if (!cancelled) timer = setTimeout(poll, 1000);
    }
    poll();
    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
  }, [jobId, onComplete]);

  async function handleStop() {
    setStopping(true);
    try {
      await stopTraining(jobId);
    } catch {
      /* ignore */
    }
  }

  if (!status) {
    return (
      <div className="rounded-2xl border p-6" style={{ backgroundColor: "var(--color-bg-card)", borderColor: "var(--color-border)" }}>
        <p className="text-sm" style={{ color: "var(--color-text-muted)" }}>Starting training…</p>
      </div>
    );
  }

  const isRunning = !TERMINAL.has(status.state);
  const chartData = (status.history || []).map((h) => ({
    iter: h.iter,
    loss: h.loss,
    best: h.best_loss,
  }));

  const stateColor =
    status.state === "error"
      ? "var(--color-danger)"
      : status.state === "done" || status.state === "stopped"
      ? "var(--color-accent)"
      : "var(--color-purple)";

  const previewSrc = status.preview_url
    ? `${status.preview_url}?t=${encodeURIComponent(status.updated_at || "")}`
    : null;

  return (
    <div
      className="rounded-2xl border p-6 space-y-4"
      style={{ backgroundColor: "var(--color-bg-card)", borderColor: "var(--color-border)" }}
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="text-base font-semibold flex items-center gap-2" style={{ color: "var(--color-text-primary)" }}>
            <Activity size={18} />
            {status.mode === "finetune" ? "Fine-tuning" : "Optimizing"} “{status.voice_name}”
            <span className="text-xs px-2 py-0.5 rounded-full" style={{ backgroundColor: "rgba(124,58,237,0.15)", color: stateColor }}>
              {status.state}
            </span>
          </h3>
          <p className="text-xs mt-1" style={{ color: "var(--color-text-muted)" }}>
            {status.engine?.toUpperCase()} · iteration {status.iter}
            {status.total ? ` / ${status.total}` : ""} · best loss {fmt(status.best_loss)}
          </p>
        </div>
        <div className="flex items-center gap-2">
          {isRunning ? (
            <button
              type="button"
              onClick={handleStop}
              disabled={stopping || status.state === "stopping"}
              className="flex items-center gap-1.5 px-4 py-2 rounded-xl text-sm font-semibold text-white disabled:opacity-50"
              style={{ backgroundColor: "var(--color-danger)" }}
            >
              <Square size={14} />
              {status.state === "stopping" || stopping ? "Stopping…" : "Stop & keep best"}
            </button>
          ) : (
            <button
              type="button"
              onClick={() => onClose?.()}
              className="flex items-center gap-1.5 px-4 py-2 rounded-xl text-sm border"
              style={{ borderColor: "var(--color-border)", color: "var(--color-text-secondary)" }}
            >
              <X size={14} />
              Close
            </button>
          )}
        </div>
      </div>

      {status.message && (
        <div className="text-xs flex items-center gap-2" style={{ color: "var(--color-text-secondary)" }}>
          {status.state === "done" || status.state === "stopped" ? (
            <CheckCircle2 size={14} style={{ color: "var(--color-accent)" }} />
          ) : null}
          {status.message}
        </div>
      )}

      {status.error && (
        <div
          className="rounded-xl border px-3 py-2 text-xs flex items-center gap-2"
          style={{ backgroundColor: "rgba(239,68,68,0.1)", borderColor: "var(--color-danger)", color: "var(--color-danger)" }}
        >
          <AlertCircle size={14} />
          {status.error}
        </div>
      )}

      <div className="h-64 w-full">
        {chartData.length > 0 ? (
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData} margin={{ top: 10, right: 16, bottom: 4, left: -8 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--color-border)" />
              <XAxis dataKey="iter" stroke="var(--color-text-muted)" fontSize={11} />
              <YAxis stroke="var(--color-text-muted)" fontSize={11} domain={["auto", "auto"]} />
              <Tooltip
                contentStyle={{
                  backgroundColor: "var(--color-bg-input)",
                  border: "1px solid var(--color-border)",
                  borderRadius: 8,
                  fontSize: 12,
                }}
              />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Line type="monotone" dataKey="loss" name="loss" stroke="var(--color-purple)" dot={false} strokeWidth={1.5} isAnimationActive={false} />
              <Line type="monotone" dataKey="best" name="best" stroke="var(--color-accent)" dot={false} strokeWidth={2} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        ) : (
          <div className="h-full flex items-center justify-center text-sm" style={{ color: "var(--color-text-muted)" }}>
            Waiting for first iteration…
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="rounded-xl border p-3 space-y-2" style={{ borderColor: "var(--color-border)" }}>
          <p className="text-xs font-semibold" style={{ color: "var(--color-text-secondary)" }}>Best parameters</p>
          <ParamGrid params={status.best_params} />
        </div>
        <div className="rounded-xl border p-3 space-y-2" style={{ borderColor: "var(--color-border)" }}>
          <p className="text-xs font-semibold" style={{ color: "var(--color-text-secondary)" }}>Current parameters</p>
          <ParamGrid params={status.current_params} />
        </div>
      </div>

      {previewSrc && (
        <div className="space-y-1.5">
          <p className="text-xs font-semibold" style={{ color: "var(--color-text-secondary)" }}>Best preview</p>
          <AudioPlayer src={previewSrc} title="Optimized preview" />
        </div>
      )}
    </div>
  );
}
