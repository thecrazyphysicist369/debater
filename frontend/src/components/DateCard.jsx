import { Calendar, MessageSquare, Users } from "lucide-react";

function formatDate(dateStr) {
  const d = new Date(dateStr + "T00:00:00");
  return d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

export default function DateCard({ date, messageCount, contributors, isSelected, onToggle, topics, onTopicToggle, selectedTopics }) {
  return (
    <div
      className="rounded-xl border p-5 cursor-pointer transition-all duration-200"
      style={{
        backgroundColor: isSelected ? "var(--color-bg-hover)" : "var(--color-bg-card)",
        borderColor: isSelected ? "var(--color-accent)" : "var(--color-border)",
        boxShadow: isSelected ? "0 0 0 1px var(--color-accent)" : "none",
      }}
      onClick={onToggle}
    >
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg flex items-center justify-center"
            style={{ backgroundColor: isSelected ? "rgba(6,182,212,0.15)" : "var(--color-bg-hover)" }}>
            <Calendar size={18} style={{ color: isSelected ? "var(--color-accent)" : "var(--color-text-muted)" }} />
          </div>
          <div>
            <p className="font-semibold text-sm" style={{ color: "var(--color-text-primary)" }}>
              {formatDate(date)}
            </p>
            <div className="flex items-center gap-3 mt-1">
              <span className="flex items-center gap-1 text-xs" style={{ color: "var(--color-text-muted)" }}>
                <MessageSquare size={12} /> {messageCount} messages
              </span>
            </div>
          </div>
        </div>

        <div className="w-5 h-5 rounded-md border-2 flex items-center justify-center transition-colors"
          style={{
            borderColor: isSelected ? "var(--color-accent)" : "var(--color-border)",
            backgroundColor: isSelected ? "var(--color-accent)" : "transparent",
          }}>
          {isSelected && <span className="text-white text-xs font-bold">✓</span>}
        </div>
      </div>

      <div className="mt-3 flex items-center gap-1 flex-wrap">
        <Users size={12} style={{ color: "var(--color-text-muted)" }} />
        {contributors.slice(0, 4).map((c) => (
          <span key={c.name} className="text-xs px-2 py-0.5 rounded-full"
            style={{ backgroundColor: "var(--color-bg-hover)", color: "var(--color-text-secondary)" }}>
            {c.name} ({c.count})
          </span>
        ))}
      </div>

      {topics && topics.length > 0 && (
        <div className="mt-3 pt-3 border-t" style={{ borderColor: "var(--color-border)" }}>
          <p className="text-xs font-medium mb-2" style={{ color: "var(--color-text-muted)" }}>Topics</p>
          <div className="flex flex-wrap gap-1.5">
            {topics.map((t) => {
              const sel = selectedTopics?.includes(t.title);
              return (
                <button
                  key={t.title}
                  onClick={(e) => { e.stopPropagation(); onTopicToggle?.(t.title); }}
                  className="text-xs px-3 py-1 rounded-full border transition-colors font-medium"
                  style={{
                    borderColor: sel ? "var(--color-purple)" : "var(--color-border)",
                    backgroundColor: sel ? "rgba(139,92,246,0.15)" : "transparent",
                    color: sel ? "var(--color-purple)" : "var(--color-text-secondary)",
                  }}
                >
                  {t.title}
                </button>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
