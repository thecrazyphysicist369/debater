import { Mic, Trash2, Play, Cpu } from "lucide-react";
import { useState } from "react";

export default function VoiceCard({ voice, onDelete, onPreview }) {
  const [isDeleting, setIsDeleting] = useState(false);
  const [isPreviewing, setIsPreviewing] = useState(false);

  const handleDelete = async (e) => {
    e.stopPropagation();
    setIsDeleting(true);
    await onDelete(voice.id);
    setIsDeleting(false);
  };

  const handlePreview = async (e) => {
    e.stopPropagation();
    setIsPreviewing(true);
    await onPreview(voice.id);
    setIsPreviewing(false);
  };

  return (
    <div className="rounded-xl border p-4 transition-all duration-200 hover:border-opacity-60"
      style={{ backgroundColor: "var(--color-bg-card)", borderColor: "var(--color-border)" }}>
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl flex items-center justify-center"
            style={{ background: "linear-gradient(135deg, var(--color-accent), var(--color-purple))" }}>
            <Mic size={18} className="text-white" />
          </div>
          <div>
            <p className="font-semibold text-sm" style={{ color: "var(--color-text-primary)" }}>
              {voice.name}
            </p>
            <div className="flex items-center gap-2 mt-0.5">
              <Cpu size={11} style={{ color: "var(--color-text-muted)" }} />
              <span className="text-xs" style={{ color: "var(--color-text-muted)" }}>
                {voice.engine === "xtts" ? "XTTS v2" : "StyleTTS2"}
              </span>
            </div>
          </div>
        </div>

        <div className="flex gap-1.5">
          <button onClick={handlePreview} disabled={isPreviewing}
            className="w-8 h-8 rounded-lg flex items-center justify-center transition-colors"
            style={{ backgroundColor: "var(--color-bg-hover)", color: "var(--color-accent)" }}>
            {isPreviewing ? (
              <div className="w-4 h-4 rounded-full border-2 border-t-transparent animate-spin"
                style={{ borderColor: "var(--color-accent)", borderTopColor: "transparent" }} />
            ) : (
              <Play size={14} />
            )}
          </button>
          <button onClick={handleDelete} disabled={isDeleting}
            className="w-8 h-8 rounded-lg flex items-center justify-center transition-colors"
            style={{ backgroundColor: "var(--color-bg-hover)", color: "var(--color-danger)" }}>
            {isDeleting ? (
              <div className="w-4 h-4 rounded-full border-2 border-t-transparent animate-spin"
                style={{ borderColor: "var(--color-danger)", borderTopColor: "transparent" }} />
            ) : (
              <Trash2 size={14} />
            )}
          </button>
        </div>
      </div>

      <p className="text-xs mt-3 truncate" style={{ color: "var(--color-text-muted)" }}>
        Created {new Date(voice.created_at).toLocaleDateString()}
      </p>
    </div>
  );
}
