import { Mic, Trash2, Play, Cpu, Settings2 } from "lucide-react";
import { useState } from "react";

export default function VoiceCard({ voice, onDelete, onPlay, onEdit }) {
  const [isDeleting, setIsDeleting] = useState(false);

  const handleDelete = async (e) => {
    e.stopPropagation();
    setIsDeleting(true);
    await onDelete(voice.id);
    setIsDeleting(false);
  };

  const handlePlay = (e) => {
    e.stopPropagation();
    onPlay(voice);
  };

  const handleEdit = (e) => {
    e.stopPropagation();
    onEdit(voice);
  };

  const hasPreview = Boolean(voice.preview_audio_url);

  return (
    <div
      className="rounded-xl border p-4 transition-all duration-200 hover:border-opacity-60"
      style={{ backgroundColor: "var(--color-bg-card)", borderColor: "var(--color-border)" }}
    >
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-3 min-w-0">
          <div
            className="w-10 h-10 rounded-xl flex items-center justify-center shrink-0"
            style={{ background: "linear-gradient(135deg, var(--color-accent), var(--color-purple))" }}
          >
            <Mic size={18} className="text-white" />
          </div>
          <div className="min-w-0">
            <p className="font-semibold text-sm truncate" style={{ color: "var(--color-text-primary)" }}>
              {voice.name}
            </p>
            <div className="flex items-center gap-2 mt-0.5 flex-wrap">
              <Cpu size={11} style={{ color: "var(--color-text-muted)" }} />
              <span className="text-xs" style={{ color: "var(--color-text-muted)" }}>
                {voice.engine === "xtts" ? "XTTS v2" : "StyleTTS2"}
              </span>
              {voice.tags?.length > 0 && (
                <span className="text-[10px] truncate max-w-[140px]" style={{ color: "var(--color-accent)" }}>
                  {voice.tags.join(" · ")}
                </span>
              )}
            </div>
          </div>
        </div>

        <div className="flex gap-1.5 shrink-0">
          <button
            type="button"
            onClick={handlePlay}
            disabled={!hasPreview}
            title={hasPreview ? "Play saved preview" : "No preview file"}
            className="w-8 h-8 rounded-lg flex items-center justify-center transition-colors disabled:opacity-35"
            style={{ backgroundColor: "var(--color-bg-hover)", color: "var(--color-accent)" }}
          >
            <Play size={14} />
          </button>
          <button
            type="button"
            onClick={handleEdit}
            className="w-8 h-8 rounded-lg flex items-center justify-center transition-colors"
            style={{ backgroundColor: "var(--color-bg-hover)", color: "var(--color-text-secondary)" }}
            title="Rename, tags, synthesis settings"
          >
            <Settings2 size={14} />
          </button>
          <button
            type="button"
            onClick={handleDelete}
            disabled={isDeleting}
            className="w-8 h-8 rounded-lg flex items-center justify-center transition-colors"
            style={{ backgroundColor: "var(--color-bg-hover)", color: "var(--color-danger)" }}
          >
            {isDeleting ? (
              <div
                className="w-4 h-4 rounded-full border-2 border-t-transparent animate-spin"
                style={{ borderColor: "var(--color-danger)", borderTopColor: "transparent" }}
              />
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
