import { useState, useEffect, useMemo } from "react";
import { Plus, Mic, AlertCircle, Settings2, ChevronDown, ChevronRight, Zap } from "lucide-react";
import VoiceCard from "../components/VoiceCard";
import AudioPlayer from "../components/AudioPlayer";
import ModelSelector from "../components/ModelSelector";
import TrainingPanel from "../components/TrainingPanel";
import {
  VoiceBoxCreationFields,
  VoiceBoxSynthesisFields,
  ReferenceTextField,
  engineLabel,
} from "../components/VoiceBoxFields";
import {
  listVoices,
  createVoice,
  deleteVoice,
  getVoiceDefaults,
  getVoice,
  patchVoice,
  startOptimization,
  startFinetune,
  getActiveTraining,
} from "../api/client";

function deepClone(v) {
  return v == null ? v : JSON.parse(JSON.stringify(v));
}

function NumField({ label, k, value, onChange, step = 1, min, max, hint }) {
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
        style={{
          backgroundColor: "var(--color-bg-input)",
          borderColor: "var(--color-border)",
          color: "var(--color-text-primary)",
        }}
      />
      {hint && (
        <span className="text-[10px] leading-tight" style={{ color: "var(--color-text-muted)" }}>
          {hint}
        </span>
      )}
    </div>
  );
}

function BoolField({ label, k, value, onChange }) {
  return (
    <label className="flex items-center gap-2 cursor-pointer text-xs" style={{ color: "var(--color-text-secondary)" }}>
      <input
        type="checkbox"
        checked={!!value}
        onChange={(e) => onChange(k, e.target.checked)}
        className="rounded"
      />
      {label}
    </label>
  );
}

function TextField({ label, k, value, onChange, placeholder }) {
  return (
    <div className="flex flex-col gap-0.5">
      <label className="text-xs font-medium" style={{ color: "var(--color-text-muted)" }}>
        {label}
      </label>
      <input
        type="text"
        value={value ?? ""}
        onChange={(e) => onChange(k, e.target.value)}
        placeholder={placeholder}
        className="rounded-lg border px-2 py-1.5 text-sm outline-none"
        style={{
          backgroundColor: "var(--color-bg-input)",
          borderColor: "var(--color-border)",
          color: "var(--color-text-primary)",
        }}
      />
    </div>
  );
}

function XttsCreationFields({ form, onChange }) {
  return (
    <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
      <NumField label="gpt_cond_len" k="gpt_cond_len" value={form.gpt_cond_len} onChange={onChange} min={1} max={120} hint="Seconds of ref used for GPT latents" />
      <NumField label="gpt_cond_chunk_len" k="gpt_cond_chunk_len" value={form.gpt_cond_chunk_len} onChange={onChange} min={1} max={120} />
      <NumField label="max_ref_len" k="max_ref_len" value={form.max_ref_len} onChange={onChange} min={1} max={120} hint="Cap each reference chunk (seconds)" />
      <BoolField label="sound_norm_refs" k="sound_norm_refs" value={form.sound_norm_refs} onChange={onChange} />
      <NumField label="segment_seconds" k="segment_seconds" value={form.segment_seconds} onChange={onChange} step={0.5} min={5} max={29.5} hint="Split long uploads into segments" />
    </div>
  );
}

function XttsSynthesisFields({ form, onChange }) {
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
        <TextField label="language" k="language" value={form.language} onChange={onChange} placeholder="en" />
        <NumField label="temperature" k="temperature" value={form.temperature} onChange={onChange} step={0.05} min={0.01} max={1.5} />
        <NumField label="length_penalty" k="length_penalty" value={form.length_penalty} onChange={onChange} step={0.1} min={0.5} max={5} />
        <NumField label="repetition_penalty" k="repetition_penalty" value={form.repetition_penalty} onChange={onChange} step={0.5} min={1} max={40} />
        <NumField label="top_k" k="top_k" value={form.top_k} onChange={onChange} min={1} max={100} />
        <NumField label="top_p" k="top_p" value={form.top_p} onChange={onChange} step={0.05} min={0.05} max={1} />
        <NumField label="speed" k="speed" value={form.speed} onChange={onChange} step={0.05} min={0.2} max={2} />
        <NumField label="num_beams" k="num_beams" value={form.num_beams} onChange={onChange} min={1} max={8} />
      </div>
      <div className="flex flex-wrap gap-4">
        <BoolField label="split_sentences (Coqui pipeline)" k="split_sentences" value={form.split_sentences} onChange={onChange} />
        <BoolField label="enable_text_splitting (XTTS tokenizer)" k="enable_text_splitting" value={form.enable_text_splitting} onChange={onChange} />
        <BoolField label="do_sample" k="do_sample" value={form.do_sample} onChange={onChange} />
      </div>
    </div>
  );
}

function StylettsSynthesisFields({ form, onChange }) {
  return (
    <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
      <NumField label="alpha (style vs timbre)" k="alpha" value={form.alpha} onChange={onChange} step={0.05} min={0} max={1} />
      <NumField label="beta" k="beta" value={form.beta} onChange={onChange} step={0.05} min={0} max={1} />
      <NumField label="diffusion_steps" k="diffusion_steps" value={form.diffusion_steps} onChange={onChange} min={1} max={50} />
      <NumField label="embedding_scale" k="embedding_scale" value={form.embedding_scale} onChange={onChange} step={0.1} min={0.1} max={3} />
      <NumField label="output_sample_rate" k="output_sample_rate" value={form.output_sample_rate} onChange={onChange} min={8000} max={48000} />
      <NumField label="long_t (long-form bias)" k="long_t" value={form.long_t} onChange={onChange} step={0.05} min={0} max={2} />
    </div>
  );
}

function ModePill({ active, label, hint, onClick, disabled }) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className="flex-1 rounded-xl border px-3 py-2 text-left transition-all disabled:opacity-40"
      style={{
        borderColor: active ? "var(--color-accent)" : "var(--color-border)",
        backgroundColor: active ? "rgba(124,58,237,0.12)" : "var(--color-bg-input)",
      }}
    >
      <div className="text-sm font-semibold" style={{ color: "var(--color-text-primary)" }}>{label}</div>
      <div className="text-[10px] leading-tight mt-0.5" style={{ color: "var(--color-text-muted)" }}>{hint}</div>
    </button>
  );
}

function TrainingControls({ mode, engine, defaults, optForm, setOptForm, ftForm, setFtForm }) {
  const td = defaults?.training;
  if (!td) return null;

  function patchOpt(k, v) {
    setOptForm((p) => ({ ...p, [k]: v }));
  }
  function patchWeight(term, v) {
    setOptForm((p) => ({ ...p, weights: { ...p.weights, [term]: v } }));
  }
  function patchEnabled(term, v) {
    setOptForm((p) => ({ ...p, enabled: { ...p.enabled, [term]: v } }));
  }
  function patchFt(k, v) {
    setFtForm((p) => ({ ...p, [k]: v }));
  }

  if (mode === "finetune") {
    return (
      <div className="space-y-4 rounded-xl border p-4" style={{ borderColor: "var(--color-border)" }}>
        <p className="text-xs leading-relaxed" style={{ color: "var(--color-text-muted)" }}>
          Real XTTS GPT fine-tune on the uploaded clip (Whisper auto-transcribes it). GPU-only and time-intensive;
          a single short clip gives limited gains. Loss streams live; Stop keeps the latest checkpoint.
        </p>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <NumField label="epochs" k="epochs" value={ftForm.epochs} onChange={patchFt} min={1} max={200} />
          <NumField label="batch_size" k="batch_size" value={ftForm.batch_size} onChange={patchFt} min={1} max={16} />
          <NumField label="grad_accum" k="grad_accum" value={ftForm.grad_accum} onChange={patchFt} min={1} max={64} />
          <NumField label="learning_rate" k="learning_rate" value={ftForm.learning_rate} onChange={patchFt} step={0.000001} min={0} />
        </div>
      </div>
    );
  }

  // optimize mode
  return (
    <div className="space-y-4 rounded-xl border p-4" style={{ borderColor: "var(--color-border)" }}>
      <p className="text-xs leading-relaxed" style={{ color: "var(--color-text-muted)" }}>
        Black-box search over {engine === "styletts2" ? "StyleTTS2" : "XTTS"} knobs. Each iteration synthesizes the
        eval text and scores it against a held-out slice of your clip; the optimizer keeps the best-sounding settings.
      </p>
      <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
        <div className="flex flex-col gap-0.5">
          <label className="text-xs font-medium" style={{ color: "var(--color-text-muted)" }}>strategy (optimizer)</label>
          <select
            value={optForm.strategy}
            onChange={(e) => patchOpt("strategy", e.target.value)}
            className="rounded-lg border px-2 py-1.5 text-sm outline-none"
            style={{ backgroundColor: "var(--color-bg-input)", borderColor: "var(--color-border)", color: "var(--color-text-primary)" }}
          >
            {td.strategies.map((s) => (
              <option key={s.value} value={s.value}>{s.label}</option>
            ))}
          </select>
        </div>
        <NumField label="iterations (loops)" k="iterations" value={optForm.iterations} onChange={patchOpt} min={1} max={500} />
        <NumField label="samples_per_trial" k="samples_per_trial" value={optForm.samples_per_trial} onChange={patchOpt} min={1} max={5} hint="Avg to tame randomness" />
        <NumField label="patience (early stop)" k="patience" value={optForm.patience} onChange={patchOpt} min={0} max={100} hint="0 = off" />
        <NumField label="seed" k="seed" value={optForm.seed} onChange={patchOpt} min={0} />
        <NumField label="holdout_frac" k="holdout_frac" value={optForm.holdout_frac} onChange={patchOpt} step={0.05} min={0.1} max={0.5} />
      </div>

      <div className="flex flex-col gap-1">
        <label className="text-xs font-medium" style={{ color: "var(--color-text-muted)" }}>eval text source</label>
        <select
          value={optForm.eval_mode || "match_target"}
          onChange={(e) => patchOpt("eval_mode", e.target.value)}
          className="rounded-lg border px-2 py-1.5 text-sm outline-none"
          style={{ backgroundColor: "var(--color-bg-input)", borderColor: "var(--color-border)", color: "var(--color-text-primary)" }}
        >
          <option value="match_target">Match target (auto-transcribe held-out slice) — recommended</option>
          <option value="custom">Custom text</option>
        </select>
        {(optForm.eval_mode || "match_target") === "match_target" ? (
          <p className="text-xs" style={{ color: "var(--color-text-muted)" }}>
            Synthesizes the same words your clip says, so pitch/MCD/ASR scores are comparable and the loss is far less noisy.
          </p>
        ) : (
          <textarea
            rows={2}
            value={optForm.eval_text}
            onChange={(e) => patchOpt("eval_text", e.target.value)}
            className="rounded-lg border px-2 py-1.5 text-sm outline-none resize-y"
            style={{ backgroundColor: "var(--color-bg-input)", borderColor: "var(--color-border)", color: "var(--color-text-primary)" }}
          />
        )}
      </div>

      <div className="space-y-2">
        <p className="text-sm font-medium" style={{ color: "var(--color-text-secondary)" }}>Loss function (weighted terms)</p>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
          {td.loss_terms.map((t) => (
            <div key={t.key} className="flex items-center gap-2 rounded-lg border px-2 py-1.5" style={{ borderColor: "var(--color-border)" }}>
              <input
                type="checkbox"
                checked={optForm.enabled?.[t.key] ?? t.enabled}
                onChange={(e) => patchEnabled(t.key, e.target.checked)}
              />
              <span className="text-xs flex-1" style={{ color: "var(--color-text-secondary)" }}>{t.label}</span>
              <input
                type="number"
                step={0.1}
                min={0}
                value={optForm.weights?.[t.key] ?? t.weight}
                onChange={(e) => patchWeight(t.key, e.target.value === "" ? 0 : parseFloat(e.target.value))}
                disabled={!(optForm.enabled?.[t.key] ?? t.enabled)}
                className="w-16 rounded border px-1.5 py-1 text-xs outline-none disabled:opacity-40"
                style={{ backgroundColor: "var(--color-bg-input)", borderColor: "var(--color-border)", color: "var(--color-text-primary)" }}
              />
            </div>
          ))}
        </div>
        <p className="text-[10px]" style={{ color: "var(--color-text-muted)" }}>
          The ASR term downloads Whisper on first use. Speaker-similarity reuses the XTTS encoder (no extra download).
        </p>
      </div>
    </div>
  );
}

export default function VoiceLab() {
  const [voices, setVoices] = useState([]);
  const [showForm, setShowForm] = useState(false);
  const [name, setName] = useState("");
  const [previewLanguage, setPreviewLanguage] = useState("en");
  const [engine, setEngine] = useState("xtts");
  const [file, setFile] = useState(null);
  const [isCreating, setIsCreating] = useState(false);
  const [error, setError] = useState("");
  const [previewUrl, setPreviewUrl] = useState(null);
  const [defaults, setDefaults] = useState(null);
  const [showAdvancedCreate, setShowAdvancedCreate] = useState(false);
  const [creationForm, setCreationForm] = useState({});
  const [synthesisForm, setSynthesisForm] = useState({});
  const [editId, setEditId] = useState(null);
  const [editLoading, setEditLoading] = useState(false);
  const [editState, setEditState] = useState(null);
  const [isSavingEdit, setIsSavingEdit] = useState(false);
  const [trainMode, setTrainMode] = useState("quick");
  const [optForm, setOptForm] = useState(null);
  const [ftForm, setFtForm] = useState(null);
  const [activeJobId, setActiveJobId] = useState(null);
  const [referenceTextMode, setReferenceTextMode] = useState("manual");

  const vbOptions = defaults?.voicebox || {};

  useEffect(() => {
    loadVoices();
    getVoiceDefaults()
      .then(setDefaults)
      .catch(() => {});
    getActiveTraining()
      .then((a) => {
        if (a?.active && a.job_id) setActiveJobId(a.job_id);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    const td = defaults?.training;
    if (!td) return;
    setOptForm((prev) =>
      prev || {
        strategy: td.optimize.strategy,
        iterations: td.optimize.iterations,
        patience: td.optimize.patience,
        samples_per_trial: td.optimize.samples_per_trial,
        seed: td.optimize.seed,
        asr_size: td.optimize.asr_size,
        holdout_frac: td.optimize.holdout_frac,
        eval_mode: td.optimize.eval_mode || "match_target",
        eval_text: td.eval_text,
        weights: Object.fromEntries(td.loss_terms.map((t) => [t.key, t.weight])),
        enabled: Object.fromEntries(td.loss_terms.map((t) => [t.key, t.enabled])),
      },
    );
    setFtForm((prev) => prev || { ...td.finetune });
  }, [defaults]);

  useEffect(() => {
    if (trainMode === "finetune" && engine !== "xtts") setTrainMode("quick");
    if (engine === "voicebox" && trainMode !== "quick") setTrainMode("quick");
  }, [engine, trainMode]);

  useEffect(() => {
    if (!defaults) return;
    const key = engine === "styletts2" ? "styletts2" : engine === "voicebox" ? "voicebox" : "xtts";
    setCreationForm(deepClone(defaults[key]?.creation || {}));
    setSynthesisForm(deepClone(defaults[key]?.synthesis || {}));
  }, [defaults, engine]);

  const creationDocs = useMemo(() => {
    const key = engine === "styletts2" ? "styletts2" : engine === "voicebox" ? "voicebox" : "xtts";
    return defaults?.[key]?.docs;
  }, [defaults, engine]);

  async function loadVoices() {
    try {
      const data = await listVoices();
      setVoices(data);
    } catch {
      /* backend might not be ready */
    }
  }

  function patchCreation(k, v) {
    setCreationForm((prev) => ({ ...prev, [k]: v }));
  }

  function patchSynth(k, v) {
    setSynthesisForm((prev) => ({ ...prev, [k]: v }));
  }

  async function handleCreate(e) {
    e.preventDefault();
    if (!name.trim() || !file) return;
    setIsCreating(true);
    setError("");
    try {
      const created = await createVoice(name.trim(), engine, file, {
        previewLanguage,
        creationMethod: trainMode === "quick" ? "quick" : trainMode,
        optimizer: trainMode === "optimize" ? optForm?.strategy : undefined,
        creationParams: creationForm,
        synthesisParams: synthesisForm,
        referenceText: creationForm.reference_text,
        referenceTextMode,
      });

      if (trainMode !== "quick" && created?.id) {
        try {
          let job;
          if (trainMode === "finetune") {
            job = await startFinetune({
              voice_id: created.id,
              language: previewLanguage || "en",
              ...ftForm,
            });
          } else {
            job = await startOptimization({
              voice_id: created.id,
              language: previewLanguage || "en",
              preview_language: previewLanguage || "en",
              strategy: optForm.strategy,
              iterations: Number(optForm.iterations),
              patience: Number(optForm.patience),
              samples_per_trial: Number(optForm.samples_per_trial),
              seed: Number(optForm.seed),
              holdout_frac: Number(optForm.holdout_frac),
              asr_size: optForm.asr_size,
              eval_mode: optForm.eval_mode || "match_target",
              eval_text: optForm.eval_text,
              weights: optForm.weights,
              enabled: optForm.enabled,
            });
          }
          if (job?.job_id) setActiveJobId(job.job_id);
        } catch (jobErr) {
          setError(jobErr.response?.data?.detail || "Could not start training job");
        }
      }

      setName("");
      setPreviewLanguage("en");
      setFile(null);
      setShowForm(false);
      setShowAdvancedCreate(false);
      await loadVoices();
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to create voice profile");
    }
    setIsCreating(false);
  }

  async function handleDelete(voiceId) {
    try {
      await deleteVoice(voiceId);
      setVoices((prev) => prev.filter((v) => v.id !== voiceId));
      if (editId === voiceId) {
        setEditId(null);
        setEditState(null);
      }
    } catch {
      /* ignore */
    }
  }

  function handlePlay(voice) {
    if (voice.preview_audio_url) {
      setPreviewUrl(voice.preview_audio_url);
    } else {
      setError("No saved preview for this profile yet.");
    }
  }

  async function openEdit(voice) {
    setEditId(voice.id);
    setEditLoading(true);
    setError("");
    try {
      const detail = await getVoice(voice.id);
      const eng = detail.engine === "styletts2" ? "styletts2" : detail.engine === "voicebox" ? "voicebox" : "xtts";
      const cr = deepClone(detail.creation_params?.[eng] || defaults?.[eng]?.creation || {});
      const sy = deepClone(detail.synthesis_params?.[eng] || defaults?.[eng]?.synthesis || {});
      setEditState({
        ...detail,
        _creation: cr,
        _synthesis: sy,
        _tagsStr: (detail.tags || []).join(", "),
        _previewLanguage: detail.preview_language || "en",
      });
    } catch (err) {
      setError(err.response?.data?.detail || "Could not load voice details");
      setEditId(null);
    }
    setEditLoading(false);
  }

  async function saveEdit() {
    if (!editState) return;
    setIsSavingEdit(true);
    setError("");
    try {
      const eng = editState.engine === "styletts2" ? "styletts2" : editState.engine === "voicebox" ? "voicebox" : "xtts";
      const tags = editState._tagsStr
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean);
      await patchVoice(editState.id, {
        name: editState.name,
        tags,
        preview_language: editState._previewLanguage,
        creation_params: { [eng]: editState._creation },
        synthesis_params: { [eng]: editState._synthesis },
      });
      setEditId(null);
      setEditState(null);
      await loadVoices();
    } catch (err) {
      setError(err.response?.data?.detail || "Save failed");
    }
    setIsSavingEdit(false);
  }

  function patchEditCreation(k, v) {
    setEditState((s) => (s ? { ...s, _creation: { ...s._creation, [k]: v } } : s));
  }

  function patchEditSynth(k, v) {
    setEditState((s) => (s ? { ...s, _synthesis: { ...s._synthesis, [k]: v } } : s));
  }

  return (
    <div className="max-w-4xl mx-auto space-y-8">
      <div className="flex items-start justify-between">
        <div>
          <h2 className="text-2xl font-bold" style={{ color: "var(--color-text-primary)" }}>
            Voice Lab
          </h2>
          <p className="text-sm mt-1" style={{ color: "var(--color-text-muted)" }}>
            Clone voices; preview is generated once and saved. Play uses the cached file.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowForm(!showForm)}
          className="flex items-center gap-2 px-5 py-2.5 rounded-xl text-sm font-semibold text-white transition-all"
          style={{ background: "linear-gradient(135deg, var(--color-accent), var(--color-purple))" }}
        >
          <Plus size={16} />
          Add Voice
        </button>
      </div>

      {error && (
        <div
          className="rounded-xl border px-4 py-3 text-sm flex items-center gap-2"
          style={{
            backgroundColor: "rgba(239,68,68,0.1)",
            borderColor: "var(--color-danger)",
            color: "var(--color-danger)",
          }}
        >
          <AlertCircle size={16} />
          {error}
        </div>
      )}

      {activeJobId && (
        <TrainingPanel
          jobId={activeJobId}
          onComplete={() => loadVoices()}
          onClose={() => {
            setActiveJobId(null);
            loadVoices();
          }}
        />
      )}

      {showForm && (
        <form onSubmit={handleCreate} className="rounded-2xl border p-6 space-y-5" style={{ backgroundColor: "var(--color-bg-card)", borderColor: "var(--color-border)" }}>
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
                { value: "voicebox", label: "Voice Box" },
              ]}
            />
          </div>

          <div className="flex flex-col gap-1.5">
            <label className="text-xs font-medium" style={{ color: "var(--color-text-muted)" }}>
              Preview language (sample script)
            </label>
            <input
              type="text"
              value={previewLanguage}
              onChange={(e) => setPreviewLanguage(e.target.value)}
              placeholder="en or hi"
              className="rounded-xl border px-4 py-2.5 text-sm outline-none transition-colors max-w-xs"
              style={{
                backgroundColor: "var(--color-bg-input)",
                borderColor: "var(--color-border)",
                color: "var(--color-text-primary)",
              }}
            />
            <p className="text-[11px] leading-relaxed" style={{ color: "var(--color-text-muted)" }}>
              <strong>en</strong> - English preview script. <strong>hi</strong> - Hindi (Devanagari) preview script.
            </p>
          </div>

          <div className="flex flex-col gap-1.5">
            <label className="text-xs font-medium" style={{ color: "var(--color-text-muted)" }}>
              Voice Sample (10–30+ seconds; wav, mp3, ogg…)
            </label>
            <div
              className="rounded-xl border-2 border-dashed p-6 text-center cursor-pointer transition-colors"
              style={{ borderColor: "var(--color-border)", backgroundColor: "var(--color-bg-input)" }}
              onClick={() => document.getElementById("voice-file-input")?.click()}
            >
              <input
                id="voice-file-input"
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

          {engine === "voicebox" && (
            <ReferenceTextField
              form={creationForm}
              onChange={patchCreation}
              file={file}
              referenceMode={referenceTextMode}
              setReferenceMode={setReferenceTextMode}
            />
          )}

          <div className="space-y-2">
            <label className="text-xs font-medium" style={{ color: "var(--color-text-muted)" }}>
              On "Create Profile"
            </label>
            <div className="flex gap-2">
              <ModePill
                active={trainMode === "quick"}
                label="Quick create"
                hint="One-shot clone (current behaviour)"
                onClick={() => setTrainMode("quick")}
              />
              {engine !== "voicebox" && (
                <>
                  <ModePill
                    active={trainMode === "optimize"}
                    label="Optimize"
                    hint="Tune knobs vs your real voice"
                    onClick={() => setTrainMode("optimize")}
                  />
                  <ModePill
                    active={trainMode === "finetune"}
                    label="Fine-tune"
                    hint={engine === "xtts" ? "Train XTTS (GPU, slow)" : "XTTS only"}
                    onClick={() => setTrainMode("finetune")}
                    disabled={engine !== "xtts"}
                  />
                </>
              )}
            </div>
          </div>

          {trainMode !== "quick" && optForm && ftForm && (
            <TrainingControls
              mode={trainMode}
              engine={engine}
              defaults={defaults}
              optForm={optForm}
              setOptForm={setOptForm}
              ftForm={ftForm}
              setFtForm={setFtForm}
            />
          )}

          <button
            type="button"
            onClick={() => setShowAdvancedCreate(!showAdvancedCreate)}
            className="flex items-center gap-2 text-sm font-medium"
            style={{ color: "var(--color-accent)" }}
          >
            {showAdvancedCreate ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
            Advanced parameters (creation & synthesis)
          </button>

          {showAdvancedCreate && (
            <div className="space-y-4 rounded-xl border p-4" style={{ borderColor: "var(--color-border)" }}>
              {creationDocs?.creation && (
                <p className="text-xs leading-relaxed" style={{ color: "var(--color-text-muted)" }}>
                  {creationDocs.creation}
                </p>
              )}
              <p className="text-sm font-medium" style={{ color: "var(--color-text-secondary)" }}>
                Creation / reference
              </p>
              {engine === "voicebox" ? (
                <VoiceBoxCreationFields form={creationForm} onChange={patchCreation} vbOptions={vbOptions} />
              ) : engine === "xtts" ? (
                <XttsCreationFields form={creationForm} onChange={patchCreation} />
              ) : (
                <p className="text-xs" style={{ color: "var(--color-text-muted)" }}>
                  No extra creation knobs for StyleTTS2 in this build — reference is your uploaded sample.
                </p>
              )}
              {creationDocs?.synthesis && (
                <p className="text-xs mt-2 leading-relaxed" style={{ color: "var(--color-text-muted)" }}>
                  {creationDocs.synthesis}
                </p>
              )}
              <p className="text-sm font-medium pt-2" style={{ color: "var(--color-text-secondary)" }}>
                Synthesis defaults (saved with profile)
              </p>
              {engine === "voicebox" ? (
                <VoiceBoxSynthesisFields form={synthesisForm} onChange={patchSynth} vbOptions={vbOptions} />
              ) : engine === "xtts" ? (
                <XttsSynthesisFields form={synthesisForm} onChange={patchSynth} />
              ) : (
                <StylettsSynthesisFields form={synthesisForm} onChange={patchSynth} />
              )}
            </div>
          )}

          <div className="flex gap-3 justify-end">
            <button
              type="button"
              onClick={() => setShowForm(false)}
              className="px-5 py-2 rounded-xl text-sm border transition-colors"
              style={{
                borderColor: "var(--color-border)",
                color: "var(--color-text-secondary)",
                backgroundColor: "transparent",
              }}
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isCreating || !name.trim() || !file}
              className="flex items-center gap-2 px-5 py-2 rounded-xl text-sm font-semibold text-white transition-all disabled:opacity-40"
              style={{ background: "linear-gradient(135deg, var(--color-accent), var(--color-purple))" }}
            >
              {trainMode !== "quick" && <Zap size={15} />}
              {isCreating
                ? "Creating…"
                : trainMode === "optimize"
                ? "Create & Optimize"
                : trainMode === "finetune"
                ? "Create & Fine-tune"
                : "Create Profile"}
            </button>
          </div>
        </form>
      )}

      {previewUrl && <AudioPlayer src={previewUrl} title="Voice Preview" />}

      {voices.length === 0 ? (
        <div
          className="rounded-2xl border p-12 text-center"
          style={{ backgroundColor: "var(--color-bg-card)", borderColor: "var(--color-border)" }}
        >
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
            <VoiceCard key={v.id} voice={v} onDelete={handleDelete} onPlay={handlePlay} onEdit={openEdit} />
          ))}
        </div>
      )}

      {editId != null && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4" style={{ backgroundColor: "rgba(0,0,0,0.55)" }}>
          <div
            className="w-full max-w-2xl max-h-[90vh] overflow-y-auto rounded-2xl border p-6 space-y-4"
            style={{ backgroundColor: "var(--color-bg-card)", borderColor: "var(--color-border)" }}
          >
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-lg font-semibold flex items-center gap-2" style={{ color: "var(--color-text-primary)" }}>
                <Settings2 size={18} />
                Edit voice profile
              </h3>
              <button
                type="button"
                onClick={() => {
                  setEditId(null);
                  setEditState(null);
                }}
                className="text-sm px-3 py-1 rounded-lg border"
                style={{ borderColor: "var(--color-border)", color: "var(--color-text-muted)" }}
              >
                Close
              </button>
            </div>

            {editLoading || !editState ? (
              <p className="text-sm" style={{ color: "var(--color-text-muted)" }}>
                Loading…
              </p>
            ) : (
              <>
                <TextField
                  label="Display name (renames folder)"
                  k="name"
                  value={editState.name}
                  onChange={(k, v) => setEditState((s) => ({ ...s, [k]: v }))}
                />
                <div className="flex flex-col gap-1">
                  <label className="text-xs font-medium" style={{ color: "var(--color-text-muted)" }}>
                    Tags (comma-separated)
                  </label>
                  <input
                    type="text"
                    value={editState._tagsStr}
                    onChange={(e) => setEditState((s) => ({ ...s, _tagsStr: e.target.value }))}
                    className="rounded-lg border px-2 py-1.5 text-sm outline-none"
                    style={{
                      backgroundColor: "var(--color-bg-input)",
                      borderColor: "var(--color-border)",
                      color: "var(--color-text-primary)",
                    }}
                  />
                </div>
                <div className="flex flex-col gap-1">
                  <label className="text-xs font-medium" style={{ color: "var(--color-text-muted)" }}>
                    Preview language (regenerates preview.wav)
                  </label>
                  <input
                    type="text"
                    value={editState._previewLanguage}
                    onChange={(e) => setEditState((s) => ({ ...s, _previewLanguage: e.target.value }))}
                    placeholder="en or hi"
                    className="rounded-lg border px-2 py-1.5 text-sm outline-none max-w-xs"
                    style={{
                      backgroundColor: "var(--color-bg-input)",
                      borderColor: "var(--color-border)",
                      color: "var(--color-text-primary)",
                    }}
                  />
                </div>
                <p className="text-xs" style={{ color: "var(--color-text-muted)" }}>
                  Engine: {engineLabel(editState.engine)}. Changing synthesis or reference
                  settings regenerates <code className="text-[11px]">preview.wav</code> and replaces the previous file.
                </p>
                <p className="text-sm font-medium" style={{ color: "var(--color-text-secondary)" }}>
                  Creation / reference
                </p>
                {editState.engine === "voicebox" ? (
                  <VoiceBoxCreationFields form={editState._creation} onChange={patchEditCreation} vbOptions={vbOptions} />
                ) : editState.engine === "xtts" ? (
                  <XttsCreationFields form={editState._creation} onChange={patchEditCreation} />
                ) : (
                  <p className="text-xs" style={{ color: "var(--color-text-muted)" }}>
                    No StyleTTS2 creation knobs.
                  </p>
                )}
                <p className="text-sm font-medium pt-2" style={{ color: "var(--color-text-secondary)" }}>
                  Synthesis
                </p>
                {editState.engine === "xtts" ? (
                  <XttsSynthesisFields form={editState._synthesis} onChange={patchEditSynth} />
                ) : (
                  <StylettsSynthesisFields form={editState._synthesis} onChange={patchEditSynth} />
                )}
                <div className="flex justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => {
                      setEditId(null);
                      setEditState(null);
                    }}
                    className="px-4 py-2 rounded-xl text-sm border"
                    style={{ borderColor: "var(--color-border)", color: "var(--color-text-secondary)" }}
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    onClick={saveEdit}
                    disabled={isSavingEdit}
                    className="px-4 py-2 rounded-xl text-sm font-semibold text-white disabled:opacity-50"
                    style={{ background: "linear-gradient(135deg, var(--color-accent), var(--color-purple))" }}
                  >
                    {isSavingEdit ? "Saving…" : "Save & apply"}
                  </button>
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
