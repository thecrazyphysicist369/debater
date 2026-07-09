import { useState } from "react";
import { Mic, Loader2 } from "lucide-react";
import { transcribeVoiceSample } from "../api/client";

function fieldStyle() {
  return {
    backgroundColor: "var(--color-bg-input)",
    borderColor: "var(--color-border)",
    color: "var(--color-text-primary)",
  };
}

export function NumField({ label, k, value, onChange, step = 1, min, max, hint }) {
  return (
    <div className="flex flex-col gap-0.5">
      <label className="text-xs font-medium" style={{ color: "var(--color-text-muted)" }}>
        {label}
      </label>
      <input
        type="number"
        step={step}
        min={min}
        max={max}
        value={value ?? ""}
        onChange={(e) => onChange(k, e.target.value === "" ? null : parseFloat(e.target.value))}
        className="rounded-lg border px-2 py-1.5 text-sm outline-none"
        style={fieldStyle()}
      />
      {hint && (
        <span className="text-[10px] leading-tight" style={{ color: "var(--color-text-muted)" }}>
          {hint}
        </span>
      )}
    </div>
  );
}

export function BoolField({ label, k, value, onChange }) {
  return (
    <label className="flex items-center gap-2 cursor-pointer text-xs" style={{ color: "var(--color-text-secondary)" }}>
      <input type="checkbox" checked={!!value} onChange={(e) => onChange(k, e.target.checked)} className="rounded" />
      {label}
    </label>
  );
}

export function TextField({ label, k, value, onChange, placeholder, multiline = false, rows = 2 }) {
  const Input = multiline ? "textarea" : "input";
  return (
    <div className="flex flex-col gap-0.5">
      <label className="text-xs font-medium" style={{ color: "var(--color-text-muted)" }}>
        {label}
      </label>
      <Input
        type={multiline ? undefined : "text"}
        rows={multiline ? rows : undefined}
        value={value ?? ""}
        onChange={(e) => onChange(k, e.target.value)}
        placeholder={placeholder}
        className={`rounded-lg border px-2 py-1.5 text-sm outline-none ${multiline ? "resize-y" : ""}`}
        style={fieldStyle()}
      />
    </div>
  );
}

function SelectField({ label, k, value, onChange, options }) {
  return (
    <div className="flex flex-col gap-0.5">
      <label className="text-xs font-medium" style={{ color: "var(--color-text-muted)" }}>
        {label}
      </label>
      <select
        value={value ?? ""}
        onChange={(e) => onChange(k, e.target.value)}
        className="rounded-lg border px-2 py-1.5 text-sm outline-none"
        style={fieldStyle()}
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </div>
  );
}

function EffectParams({ effect, registry, onChange }) {
  const meta = registry?.find((e) => e.type === effect.type);
  if (!meta?.params) return null;
  return (
    <div className="grid grid-cols-2 md:grid-cols-3 gap-2 mt-2 pl-2 border-l-2" style={{ borderColor: "var(--color-border)" }}>
      {Object.entries(meta.params).map(([pk, pdef]) => (
        <NumField
          key={pk}
          label={pk}
          k={pk}
          value={effect.params?.[pk] ?? pdef.default}
          step={pdef.step ?? 0.01}
          min={pdef.min}
          max={pdef.max}
          onChange={(key, val) =>
            onChange({
              ...effect,
              params: { ...effect.params, [key]: val },
            })
          }
        />
      ))}
    </div>
  );
}

function EffectsChainEditor({ chain, registry, presets, onChange }) {
  function addEffect() {
    const first = registry?.[0];
    onChange([
      ...chain,
      {
        type: first?.type || "gain",
        enabled: true,
        params: first ? Object.fromEntries(
          Object.entries(first.params || {}).map(([k, v]) => [k, v.default])
        ) : {},
      },
    ]);
  }

  function updateAt(i, next) {
    onChange(chain.map((e, idx) => (idx === i ? next : e)));
  }

  function removeAt(i) {
    onChange(chain.filter((_, idx) => idx !== i));
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2 items-center">
        <p className="text-sm font-medium" style={{ color: "var(--color-text-secondary)" }}>
          Post-processing effects
        </p>
        {presets?.map((p) => (
          <button
            key={p.key}
            type="button"
            title={p.description}
            onClick={() => onChange(JSON.parse(JSON.stringify(p.effects_chain || [])))}
            className="text-[10px] px-2 py-1 rounded-lg border"
            style={{ borderColor: "var(--color-border)", color: "var(--color-accent)" }}
          >
            {p.name}
          </button>
        ))}
        <button
          type="button"
          onClick={addEffect}
          className="text-xs px-2 py-1 rounded-lg border ml-auto"
          style={{ borderColor: "var(--color-border)", color: "var(--color-text-secondary)" }}
        >
          + Add effect
        </button>
      </div>
      {chain.length === 0 ? (
        <p className="text-xs" style={{ color: "var(--color-text-muted)" }}>
          No effects — output is dry TTS audio.
        </p>
      ) : (
        chain.map((effect, i) => (
          <div key={i} className="rounded-lg border p-3 space-y-2" style={{ borderColor: "var(--color-border)" }}>
            <div className="flex flex-wrap gap-2 items-center">
              <select
                value={effect.type}
                onChange={(e) => {
                  const t = e.target.value;
                  const meta = registry?.find((r) => r.type === t);
                  updateAt(i, {
                    type: t,
                    enabled: true,
                    params: meta
                      ? Object.fromEntries(Object.entries(meta.params || {}).map(([k, v]) => [k, v.default]))
                      : {},
                  });
                }}
                className="rounded-lg border px-2 py-1 text-xs outline-none"
                style={fieldStyle()}
              >
                {(registry || []).map((r) => (
                  <option key={r.type} value={r.type}>
                    {r.label}
                  </option>
                ))}
              </select>
              <label className="flex items-center gap-1 text-xs" style={{ color: "var(--color-text-muted)" }}>
                <input
                  type="checkbox"
                  checked={effect.enabled !== false}
                  onChange={(e) => updateAt(i, { ...effect, enabled: e.target.checked })}
                />
                enabled
              </label>
              <button
                type="button"
                onClick={() => removeAt(i)}
                className="text-xs ml-auto"
                style={{ color: "var(--color-danger)" }}
              >
                Remove
              </button>
            </div>
            <EffectParams effect={effect} registry={registry} onChange={(next) => updateAt(i, next)} />
          </div>
        ))
      )}
    </div>
  );
}

export function VoiceBoxCreationFields({ form, onChange, vbOptions }) {
  const engines = vbOptions?.engines || [];
  const languages = vbOptions?.languages || [];
  const whisperModels = vbOptions?.whisper_models || [];

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
      <SelectField
        label="Default TTS engine (clone)"
        k="default_engine"
        value={form.default_engine}
        onChange={onChange}
        options={engines.length ? engines : [{ value: "qwen", label: "Qwen3-TTS" }]}
      />
      <SelectField
        label="Profile language"
        k="language"
        value={form.language}
        onChange={onChange}
        options={languages.length ? languages : [{ value: "en", label: "English" }]}
      />
      <TextField label="Description" k="description" value={form.description} onChange={onChange} placeholder="Optional" />
      <SelectField
        label="Whisper model (auto-transcribe)"
        k="whisper_model"
        value={form.whisper_model}
        onChange={onChange}
        options={whisperModels.length ? whisperModels : [{ value: "turbo", label: "Whisper Turbo" }]}
      />
      <div className="md:col-span-2">
        <TextField
          label="Personality (optional)"
          k="personality"
          value={form.personality}
          onChange={onChange}
          placeholder="Who this voice is, how they speak…"
          multiline
          rows={2}
        />
      </div>
    </div>
  );
}

export function ReferenceTextField({ form, onChange, file, referenceMode, setReferenceMode }) {
  const [transcribing, setTranscribing] = useState(false);
  const [transcribeError, setTranscribeError] = useState("");

  async function handleTranscribe() {
    if (!file) {
      setTranscribeError("Upload a voice sample first.");
      return;
    }
    setTranscribing(true);
    setTranscribeError("");
    try {
      const { text } = await transcribeVoiceSample(file, {
        language: form.language || "en",
        whisperModel: form.whisper_model || "turbo",
      });
      onChange("reference_text", text);
      setReferenceMode("manual");
    } catch (err) {
      setTranscribeError(err.response?.data?.detail || "Transcription failed");
    }
    setTranscribing(false);
  }

  return (
    <div className="space-y-2">
      <label className="text-xs font-medium" style={{ color: "var(--color-text-muted)" }}>
        Reference text (transcript of sample — required for VoiceBox cloning)
      </label>
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => setReferenceMode("manual")}
          className="text-xs px-3 py-1.5 rounded-lg border"
          style={{
            borderColor: referenceMode === "manual" ? "var(--color-accent)" : "var(--color-border)",
            color: referenceMode === "manual" ? "var(--color-accent)" : "var(--color-text-muted)",
          }}
        >
          Enter manually
        </button>
        <button
          type="button"
          onClick={() => setReferenceMode("transcribe")}
          className="text-xs px-3 py-1.5 rounded-lg border flex items-center gap-1"
          style={{
            borderColor: referenceMode === "transcribe" ? "var(--color-accent)" : "var(--color-border)",
            color: referenceMode === "transcribe" ? "var(--color-accent)" : "var(--color-text-muted)",
          }}
        >
          Auto-transcribe on create
        </button>
        <button
          type="button"
          onClick={handleTranscribe}
          disabled={transcribing || !file}
          className="text-xs px-3 py-1.5 rounded-lg border flex items-center gap-1 disabled:opacity-40"
          style={{ borderColor: "var(--color-border)", color: "var(--color-text-secondary)" }}
        >
          {transcribing ? <Loader2 size={12} className="animate-spin" /> : <Mic size={12} />}
          Transcribe now
        </button>
      </div>
      <textarea
        rows={3}
        value={form.reference_text ?? ""}
        onChange={(e) => onChange("reference_text", e.target.value)}
        placeholder="What the speaker says in the uploaded clip…"
        className="w-full rounded-xl border px-3 py-2 text-sm outline-none resize-y"
        style={fieldStyle()}
      />
      {referenceMode === "transcribe" && (
        <p className="text-[11px]" style={{ color: "var(--color-text-muted)" }}>
          On create, Whisper will transcribe the sample if this field is empty.
        </p>
      )}
      {transcribeError && (
        <p className="text-xs" style={{ color: "var(--color-danger)" }}>
          {transcribeError}
        </p>
      )}
    </div>
  );
}

export function VoiceBoxSynthesisFields({ form, onChange, vbOptions, showEffects = true }) {
  const engines = vbOptions?.engines || [];
  const sizeEngines = new Set(["qwen", "tada"]);

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
        <SelectField
          label="Synthesis engine"
          k="engine"
          value={form.engine}
          onChange={onChange}
          options={engines.length ? engines : [{ value: "qwen", label: "Qwen3-TTS" }]}
        />
        {sizeEngines.has(form.engine) && (
          <SelectField
            label="model_size"
            k="model_size"
            value={form.model_size}
            onChange={onChange}
            options={[
              { value: "1.7B", label: "1.7B" },
              { value: "0.6B", label: "0.6B" },
              { value: "1B", label: "1B" },
              { value: "3B", label: "3B" },
            ]}
          />
        )}
        <NumField label="seed" k="seed" value={form.seed} onChange={onChange} min={0} hint="Optional — blank = random" />
        <NumField label="max_chunk_chars" k="max_chunk_chars" value={form.max_chunk_chars} onChange={onChange} min={100} max={5000} />
        <NumField label="crossfade_ms" k="crossfade_ms" value={form.crossfade_ms} onChange={onChange} min={0} max={500} />
      </div>
      <TextField
        label="instruct (delivery control)"
        k="instruct"
        value={form.instruct}
        onChange={onChange}
        placeholder='e.g. "warm and conversational"'
        multiline
        rows={2}
      />
      <div className="flex flex-wrap gap-4">
        <BoolField label="normalize output" k="normalize" value={form.normalize} onChange={onChange} />
        <BoolField label="personality rewrite before TTS" k="personality" value={form.personality} onChange={onChange} />
      </div>
      {showEffects && (
        <EffectsChainEditor
          chain={Array.isArray(form.effects_chain) ? form.effects_chain : []}
          registry={vbOptions?.effects}
          presets={vbOptions?.builtin_presets}
          onChange={(chain) => onChange("effects_chain", chain)}
        />
      )}
    </div>
  );
}

export function engineLabel(engine) {
  if (engine === "voicebox") return "Voice Box";
  if (engine === "styletts2") return "StyleTTS2";
  return "XTTS v2";
}
