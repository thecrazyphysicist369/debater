import { useState, useEffect, useRef } from "react";
import { Plus, Mic, AlertCircle } from "lucide-react";
import VoiceCard from "../components/VoiceCard";
import AudioPlayer from "../components/AudioPlayer";
import ModelSelector from "../components/ModelSelector";
import { listVoices, createVoice, deleteVoice, previewVoice, VOICE_PREVIEW_TEXT } from "../api/client";

export default function VoiceLab() {
  const [voices, setVoices] = useState([]);
  const [showForm, setShowForm] = useState(false);
  const [name, setName] = useState("");
  const [engine, setEngine] = useState("xtts");
  const [file, setFile] = useState(null);
  const [isCreating, setIsCreating] = useState(false);
  const [error, setError] = useState("");
  const [previewUrl, setPreviewUrl] = useState(null);
  const fileRef = useRef(null);

  useEffect(() => {
    loadVoices();
  }, []);

  async function loadVoices() {
    try {
      const data = await listVoices();
      setVoices(data);
    } catch { /* backend might not be ready */ }
  }

  async function handleCreate(e) {
    e.preventDefault();
    if (!name.trim() || !file) return;
    setIsCreating(true);
    setError("");
    try {
      await createVoice(name.trim(), engine, file);
      setName("");
      setFile(null);
      setShowForm(false);
      if (fileRef.current) fileRef.current.value = "";
      await loadVoices();
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to create voice profile");
    }
    setIsCreating(false);
  }

  async function handleDelete(voiceId) {
    try {
      await deleteVoice(voiceId);
      setVoices(voices.filter((v) => v.id !== voiceId));
    } catch { /* ignore */ }
  }

  async function handlePreview(voiceId) {
    try {
      const result = await previewVoice(voiceId, VOICE_PREVIEW_TEXT);
      setPreviewUrl(result.audio_url);
    } catch (err) {
      setError(err.response?.data?.detail || "Preview failed. Is the TTS model loaded?");
    }
  }

  return (
    <div className="max-w-4xl mx-auto space-y-8">
      <div className="flex items-start justify-between">
        <div>
          <h2 className="text-2xl font-bold" style={{ color: "var(--color-text-primary)" }}>
            Voice Lab
          </h2>
          <p className="text-sm mt-1" style={{ color: "var(--color-text-muted)" }}>
            Clone and manage voices for debate generation
          </p>
        </div>
        <button
          onClick={() => setShowForm(!showForm)}
          className="flex items-center gap-2 px-5 py-2.5 rounded-xl text-sm font-semibold text-white transition-all"
          style={{ background: "linear-gradient(135deg, var(--color-accent), var(--color-purple))" }}
        >
          <Plus size={16} />
          Add Voice
        </button>
      </div>

      {error && (
        <div className="rounded-xl border px-4 py-3 text-sm flex items-center gap-2"
          style={{ backgroundColor: "rgba(239,68,68,0.1)", borderColor: "var(--color-danger)", color: "var(--color-danger)" }}>
          <AlertCircle size={16} />
          {error}
        </div>
      )}

      {showForm && (
        <form onSubmit={handleCreate} className="rounded-2xl border p-6 space-y-5"
          style={{ backgroundColor: "var(--color-bg-card)", borderColor: "var(--color-border)" }}>
          <h3 className="text-base font-semibold" style={{ color: "var(--color-text-primary)" }}>
            New Voice Profile
          </h3>

          <div className="grid grid-cols-2 gap-4">
            <div className="flex flex-col gap-1.5">
              <label className="text-xs font-medium" style={{ color: "var(--color-text-muted)" }}>
                Speaker Name (must match WhatsApp name)
              </label>
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g., Rahul"
                className="rounded-xl border px-4 py-2.5 text-sm outline-none transition-colors"
                style={{
                  backgroundColor: "var(--color-bg-input)",
                  borderColor: "var(--color-border)",
                  color: "var(--color-text-primary)",
                }}
              />
            </div>

            <ModelSelector
              label="TTS Engine"
              value={engine}
              onChange={setEngine}
              options={[
                { value: "xtts", label: "XTTS v2 (Coqui)" },
                { value: "styletts2", label: "StyleTTS2" },
              ]}
            />
          </div>

          <div className="flex flex-col gap-1.5">
            <label className="text-xs font-medium" style={{ color: "var(--color-text-muted)" }}>
              Voice Sample (10-20 seconds; wav, mp3, ogg, opus, m4a, webm, mp4, mpeg…)
            </label>
            <div className="rounded-xl border-2 border-dashed p-6 text-center cursor-pointer transition-colors"
              style={{ borderColor: "var(--color-border)", backgroundColor: "var(--color-bg-input)" }}
              onClick={() => fileRef.current?.click()}>
              <input
                ref={fileRef}
                type="file"
                accept=".wav,.mp3,.ogg,.opus,.m4a,.aac,.webm,.mp4,.mpeg,.mpg"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                className="hidden"
              />
              <Mic size={24} className="mx-auto mb-2" style={{ color: "var(--color-text-muted)" }} />
              <p className="text-sm" style={{ color: file ? "var(--color-accent)" : "var(--color-text-muted)" }}>
                {file ? file.name : "Click to upload audio sample"}
              </p>
            </div>
          </div>

          <div className="flex gap-3 justify-end">
            <button type="button" onClick={() => setShowForm(false)}
              className="px-5 py-2 rounded-xl text-sm border transition-colors"
              style={{ borderColor: "var(--color-border)", color: "var(--color-text-secondary)", backgroundColor: "transparent" }}>
              Cancel
            </button>
            <button type="submit" disabled={isCreating || !name.trim() || !file}
              className="px-5 py-2 rounded-xl text-sm font-semibold text-white transition-all disabled:opacity-40"
              style={{ background: "linear-gradient(135deg, var(--color-accent), var(--color-purple))" }}>
              {isCreating ? "Creating..." : "Create Profile"}
            </button>
          </div>
        </form>
      )}

      {previewUrl && (
        <AudioPlayer src={previewUrl} title="Voice Preview" />
      )}

      {voices.length === 0 ? (
        <div className="rounded-2xl border p-12 text-center"
          style={{ backgroundColor: "var(--color-bg-card)", borderColor: "var(--color-border)" }}>
          <Mic size={40} className="mx-auto mb-4" style={{ color: "var(--color-text-muted)" }} />
          <p className="text-base font-medium" style={{ color: "var(--color-text-secondary)" }}>
            No voice profiles yet
          </p>
          <p className="text-sm mt-1" style={{ color: "var(--color-text-muted)" }}>
            Add voice samples to clone speaker voices for debate generation
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {voices.map((v) => (
            <VoiceCard key={v.id} voice={v} onDelete={handleDelete} onPreview={handlePreview} />
          ))}
        </div>
      )}
    </div>
  );
}
