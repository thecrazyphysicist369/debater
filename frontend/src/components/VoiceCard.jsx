import { Mic, Trash2, Play, Cpu, Settings2 } from "lucide-react";
import { useState } from "react";
import { engineLabel } from "./VoiceBoxFields";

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
  const methodLabel = voice.creation_method_label || "Quick create";
  const optimizerLabel = voice.optimizer_label;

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
            <div className="flex items-center gap-1.5 mt-0.5 flex-wrap text-[11px]" style={{ color: "var(--color-text-muted)" }}>
              <Cpu size={11} className="shrink-0" />
              <span>{engineLabel(voice.engine)}</span>
              <span className="opacity-40">·</span>
              <span>{methodLabel}</span>
              {optimizerLabel && (
                <>
                  <span className="opacity-40">·</span>
                  <span>{optimizerLabel}</span>
                </>
              )}
            </div>
            {voice.tags?.length > 0 && (
              <p className="text-[10px] mt-0.5 truncate max-w-[200px]" style={{ color: "var(--color-accent)" }}>
                {voice.tags.join(" · ")}
              </p>
            )}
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
