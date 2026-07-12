import Markdown from "react-markdown";
import { Calendar, MessageSquare, Users, Eye, ChevronUp, FileAudio } from "lucide-react";

function formatDate(dateStr) {
  const d = new Date(dateStr + "T00:00:00");
  return d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

function formatDateLabel(dateStr) {
  return formatDate(dateStr);
}

const markdownComponents = {
  h1: ({ children }) => (
    <h3 className="text-base font-semibold mt-3 mb-1" style={{ color: "var(--color-text-primary)" }}>{children}</h3>
  ),
  h2: ({ children }) => (
    <h3 className="text-sm font-semibold mt-3 mb-1" style={{ color: "var(--color-text-primary)" }}>{children}</h3>
  ),
  h3: ({ children }) => (
    <h4 className="text-sm font-semibold mt-2 mb-1" style={{ color: "var(--color-text-primary)" }}>{children}</h4>
  ),
  p: ({ children }) => (
    <p className="text-sm leading-relaxed mb-3 last:mb-0" style={{ color: "var(--color-text-secondary)" }}>{children}</p>
  ),
  strong: ({ children }) => (
    <strong className="font-semibold" style={{ color: "var(--color-text-primary)" }}>{children}</strong>
  ),
  em: ({ children }) => <em className="italic">{children}</em>,
  ul: ({ children }) => (
    <ul className="list-disc pl-5 mb-3 space-y-1 text-sm" style={{ color: "var(--color-text-secondary)" }}>{children}</ul>
  ),
  ol: ({ children }) => (
    <ol className="list-decimal pl-5 mb-3 space-y-1 text-sm" style={{ color: "var(--color-text-secondary)" }}>{children}</ol>
  ),
  li: ({ children }) => <li className="leading-relaxed">{children}</li>,
};

function SummaryMarkdown({ text }) {
  if (!text) return null;
  return (
    <div className="summary-markdown">
      <Markdown components={markdownComponents}>{text}</Markdown>
    </div>
  );
}

function SummaryBody({ rows }) {
  if (!rows?.length) {
    return (
      <p className="text-sm" style={{ color: "var(--color-text-muted)" }}>
        No summary stored for this date yet.
      </p>
    );
  }
  return rows.map((row) => (
    <div key={row.id} className="space-y-3">
      <div className="flex flex-wrap items-baseline gap-2">
        <h4 className="text-sm font-semibold" style={{ color: "var(--color-text-primary)" }}>
          {row.title || "Discussion summary"}
        </h4>
        {row.dates?.length > 1 && (
          <span className="text-xs" style={{ color: "var(--color-text-muted)" }}>
            {row.dates.map(formatDateLabel).join(" · ")}
          </span>
        )}
      </div>
      {(row.topics || []).length > 0 ? (
        <div className="space-y-5">
          {row.topics.map((t) => (
            <div key={t.title}>
              {row.topics.length > 1 && (
                <p className="text-xs font-medium mb-2" style={{ color: "var(--color-purple)" }}>
                  {t.title}
                </p>
              )}
              <SummaryMarkdown text={t.summary} />
              {t.speakers?.length > 0 && (
                <div className="flex flex-wrap gap-1.5 mt-2">
                  {t.speakers.map((s) => (
                    <span key={s} className="text-xs px-2 py-0.5 rounded-full"
                      style={{ backgroundColor: "var(--color-bg-hover)", color: "var(--color-text-muted)" }}>
                      {s}
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      ) : (
        <SummaryMarkdown text={row.summary} />
      )}
    </div>
  ));
}

function TopicPills({ topics, selectedTopics, onTopicToggle }) {
  if (!topics?.length) return null;
  return (
    <div className="flex flex-wrap gap-1.5">
      {topics.map((t) => {
        const sel = selectedTopics?.includes(t.title);
        return (
          <button
            key={t.title}
            type="button"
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
  );
}

export default function DateCard({
  date,
  messageCount,
  contributors,
  isSelected,
  onToggle,
  topics,
  onTopicToggle,
  selectedTopics,
  hasSummary,
  isSummaryExpanded,
  onToggleSummary,
  summaryRows,
  onGenerateAudio,
  fullWidth = false,
}) {
  return (
    <div
      className={`space-y-0 transition-all duration-300 ${fullWidth ? "col-span-full w-full" : ""}`}
      id={isSummaryExpanded ? `date-summary-${date}` : undefined}
    >
      <div
        className="rounded-xl border p-5 cursor-pointer transition-all duration-200"
        style={{
          backgroundColor: isSelected || isSummaryExpanded ? "var(--color-bg-hover)" : "var(--color-bg-card)",
          borderColor: isSummaryExpanded || isSelected ? "var(--color-accent)" : "var(--color-border)",
          boxShadow: isSummaryExpanded || isSelected ? "0 0 0 1px var(--color-accent)" : "none",
          borderBottomLeftRadius: isSummaryExpanded ? 0 : undefined,
          borderBottomRightRadius: isSummaryExpanded ? 0 : undefined,
        }}
        onClick={onToggle}
      >
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-10 h-10 rounded-lg flex items-center justify-center flex-shrink-0"
              style={{ backgroundColor: isSelected || isSummaryExpanded ? "rgba(6,182,212,0.15)" : "var(--color-bg-hover)" }}>
              <Calendar size={18} style={{ color: isSelected || isSummaryExpanded ? "var(--color-accent)" : "var(--color-text-muted)" }} />
            </div>
            <div className="min-w-0">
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

          <div className="w-5 h-5 rounded-md border-2 flex items-center justify-center transition-colors flex-shrink-0"
            style={{
              borderColor: isSelected ? "var(--color-accent)" : "var(--color-border)",
              backgroundColor: isSelected ? "var(--color-accent)" : "transparent",
            }}>
            {isSelected && <span className="text-white text-xs font-bold">✓</span>}
          </div>
        </div>

        <div className="mt-3 flex items-center gap-1 flex-wrap">
          <Users size={12} style={{ color: "var(--color-text-muted)" }} />
          {contributors.slice(0, fullWidth ? 8 : 4).map((c) => (
            <span key={c.name} className="text-xs px-2 py-0.5 rounded-full"
              style={{ backgroundColor: "var(--color-bg-hover)", color: "var(--color-text-secondary)" }}>
              {c.name} ({c.count})
            </span>
          ))}
        </div>

        <div className="mt-3 pt-3 border-t flex flex-wrap items-center gap-2" style={{ borderColor: "var(--color-border)" }}>
          {hasSummary && (
            <button
              type="button"
              onClick={(e) => { e.stopPropagation(); onToggleSummary?.(e); }}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs font-medium transition-colors"
              style={{
                borderColor: isSummaryExpanded ? "var(--color-accent)" : "var(--color-border)",
                backgroundColor: isSummaryExpanded ? "rgba(6,182,212,0.12)" : "transparent",
                color: isSummaryExpanded ? "var(--color-accent)" : "var(--color-text-secondary)",
              }}
            >
              {isSummaryExpanded ? <ChevronUp size={12} /> : <Eye size={12} />}
              {isSummaryExpanded ? "Collapse" : "View summary"}
            </button>
          )}
          <button
            type="button"
            onClick={(e) => { e.stopPropagation(); onGenerateAudio?.(e); }}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold text-white transition-colors"
            style={{ background: "linear-gradient(135deg, var(--color-accent), var(--color-purple))" }}
          >
            <FileAudio size={12} />
            Generate audio
          </button>
          {!isSummaryExpanded && (
            <div className="flex-1 min-w-[120px] flex justify-end">
              <TopicPills topics={topics} selectedTopics={selectedTopics} onTopicToggle={onTopicToggle} />
            </div>
          )}
        </div>
      </div>

      {isSummaryExpanded && (
        <div
          className="rounded-b-xl border border-t-0 px-6 py-5 space-y-4"
          style={{
            backgroundColor: "var(--color-bg-card)",
            borderColor: "var(--color-accent)",
          }}
        >
          <div className="flex items-center justify-between gap-3">
            <p className="text-xs font-semibold uppercase tracking-wide" style={{ color: "var(--color-text-muted)" }}>
              Chat summary
            </p>
            <button
              type="button"
              onClick={(e) => { e.stopPropagation(); onToggleSummary?.(e); }}
              className="flex items-center gap-1 text-xs font-medium"
              style={{ color: "var(--color-accent)" }}
            >
              <ChevronUp size={14} />
              Collapse
            </button>
          </div>
          <div className={fullWidth ? "max-w-none" : ""}>
            <SummaryBody rows={summaryRows} />
          </div>
          {topics?.length > 0 && (
            <div className="pt-2 border-t" style={{ borderColor: "var(--color-border)" }}>
              <TopicPills topics={topics} selectedTopics={selectedTopics} onTopicToggle={onTopicToggle} />
            </div>
          )}
        </div>
      )}
    </div>
  );
}
