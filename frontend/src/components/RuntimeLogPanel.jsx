import { useEffect, useState } from "react";
import { Terminal, Trash2, RefreshCw } from "lucide-react";
import { clearRuntimeLogs, getRuntimeLogs } from "../api/client";

function colorFor(level) {
  if (level === "error") return "var(--color-danger)";
  if (level === "warning") return "var(--color-warning)";
  return "var(--color-text-secondary)";
}

export default function RuntimeLogPanel() {
  const [events, setEvents] = useState([]);
  const [collapsed, setCollapsed] = useState(false);
  const [loading, setLoading] = useState(false);

  async function loadLogs() {
    setLoading(true);
    try {
      const data = await getRuntimeLogs(300);
      setEvents(data.events || []);
    } catch {
      // ignore when backend is down
    }
    setLoading(false);
  }

  async function handleClear() {
    await clearRuntimeLogs();
    setEvents([]);
  }

  useEffect(() => {
    loadLogs();
    const id = setInterval(loadLogs, 1500);
    return () => clearInterval(id);
  }, []);

  return (
    <div
      className="border-t"
      style={{ borderColor: "var(--color-border)", backgroundColor: "var(--color-bg-secondary)" }}
    >
      <div className="h-2 cursor-row-resize" style={{ backgroundColor: "var(--color-bg-primary)" }} />
      <div className="px-4 py-2 flex items-center justify-between">
        <button
          onClick={() => setCollapsed(!collapsed)}
          className="flex items-center gap-2 text-sm font-medium"
          style={{ color: "var(--color-text-primary)" }}
        >
          <Terminal size={14} />
          Runtime Logs
          <span style={{ color: "var(--color-text-muted)" }}>({events.length})</span>
        </button>
        <div className="flex items-center gap-2">
          <button
            onClick={loadLogs}
            className="px-2 py-1 rounded text-xs flex items-center gap-1"
            style={{ backgroundColor: "var(--color-bg-hover)", color: "var(--color-text-secondary)" }}
          >
            <RefreshCw size={12} className={loading ? "animate-spin" : ""} />
            Refresh
          </button>
          <button
            onClick={handleClear}
            className="px-2 py-1 rounded text-xs flex items-center gap-1"
            style={{ backgroundColor: "var(--color-bg-hover)", color: "var(--color-danger)" }}
          >
            <Trash2 size={12} />
            Clear
          </button>
        </div>
      </div>
      {!collapsed && (
        <div
          className="px-4 pb-3 overflow-y-auto text-xs font-mono resize-y"
          style={{ minHeight: 100, maxHeight: 300, color: "var(--color-text-secondary)" }}
        >
          {events.length === 0 ? (
            <div style={{ color: "var(--color-text-muted)" }}>No runtime logs yet.</div>
          ) : (
            events.map((e, idx) => (
              <div key={`${e.timestamp}-${idx}`} className="py-0.5">
                <span style={{ color: "var(--color-text-muted)" }}>
                  {new Date(e.timestamp).toLocaleTimeString()}{" "}
                </span>
                <span style={{ color: colorFor(e.level) }}>[{e.step}]</span>{" "}
                <span>{e.message}</span>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}

