import { useState, useEffect, useRef } from "react";
import { useSearchParams } from "react-router-dom";
import Markdown from "react-markdown";
import { Play, Clock, Sparkles, History, AlertCircle, Loader, CheckCircle2, XCircle, Download } from "lucide-react";
import { engineLabel } from "../components/VoiceBoxFields";
import ModelSelector from "../components/ModelSelector";
import AudioPlayer from "../components/AudioPlayer";
import {
  listChats,
  getChatDates,
  detectTopics,
  listModels,
  generateAudio,
  getGenerationHistory,
  getTtsStatus,
  loadTtsModel,
  listVoices,
  getChatSpeakers,
  getChatSummaries,
} from "../api/client";

export default function Generate() {
  const [searchParams] = useSearchParams();
  const preselectApplied = useRef(false);
  const [chats, setChats] = useState([]);
  const [activeChat, setActiveChat] = useState(null);
  const [dates, setDates] = useState([]);
  const [selectedDates, setSelectedDates] = useState([]);
  const [models, setModels] = useState([]);
  const [selectedLLM, setSelectedLLM] = useState("");
  const [ttsEngine, setTtsEngine] = useState("xtts");
  const [topics, setTopics] = useState([]);
  const [selectedTopics, setSelectedTopics] = useState([]);
  const [isDetecting, setIsDetecting] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [generatedAudio, setGeneratedAudio] = useState(null);
  const [history, setHistory] = useState([]);
  const [error, setError] = useState("");
  const [ttsStatus, setTtsStatus] = useState({ xtts: null, styletts2: null, voicebox: null });
  const [loadingEngine, setLoadingEngine] = useState(null);
  const [voiceProfiles, setVoiceProfiles] = useState([]);
  const [chatSpeakers, setChatSpeakers] = useState([]);
  const [availableTtsEngines, setAvailableTtsEngines] = useState(["xtts", "styletts2"]);
  const [speakerVoiceMap, setSpeakerVoiceMap] = useState({});

  useEffect(() => {
    loadInitial();
  }, []);

  useEffect(() => {
    if (preselectApplied.current || chats.length === 0) return;
    const raw = searchParams.get("chatId");
    if (!raw) return;
    const chatId = Number(raw);
    if (!Number.isFinite(chatId) || !chats.some((c) => c.id === chatId)) return;
    preselectApplied.current = true;
    handleChatSelect(chatId, { preferDate: searchParams.get("date") || undefined });
  }, [chats, searchParams]);

  useEffect(() => {
    listVoices()
      .then(setVoiceProfiles)
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!activeChat || selectedDates.length === 0) {
      setChatSpeakers([]);
      return;
    }
    let cancelled = false;
    (async () => {
      try {
        const sp = await getChatSpeakers(activeChat, selectedDates);
        if (!cancelled) setChatSpeakers(sp);
      } catch {
        if (!cancelled) setChatSpeakers([]);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [activeChat, selectedDates]);

  async function loadInitial() {
    try {
      const [chatList, modelData, hist] = await Promise.all([
        listChats(), listModels(), getGenerationHistory(),
      ]);
      setChats(chatList);
      setHistory(hist);
      if (modelData.ollama_models.length > 0) {
        setModels(modelData.ollama_models);
        setSelectedLLM(modelData.ollama_models[0].name);
      }
      if (modelData.tts_engines?.length) {
        setAvailableTtsEngines(modelData.tts_engines);
      }
    } catch { /* ignore */ }
    try {
      const status = await getTtsStatus();
      setTtsStatus(status);
    } catch { /* backend might not be ready */ }
  }

  async function handleLoadEngine(engine) {
    setLoadingEngine(engine);
    setError("");
    try {
      const result = await loadTtsModel(engine);
      setTtsStatus((prev) => ({ ...prev, [engine]: result }));
    } catch (err) {
      setError(err.response?.data?.detail || `Failed to load ${engine}`);
    }
    setLoadingEngine(null);
  }

  async function handleChatSelect(chatId, { preferDate } = {}) {
    setActiveChat(chatId);
    setSelectedDates([]);
    setTopics([]);
    setSelectedTopics([]);
    setGeneratedAudio(null);
    setSpeakerVoiceMap({});
    try {
      const [d, summaries] = await Promise.all([
        getChatDates(chatId),
        getChatSummaries(chatId).catch(() => []),
      ]);
      setDates(d);

      if (preferDate && d.some((row) => row.date === preferDate)) {
        setSelectedDates([preferDate]);
        const match = summaries.find((s) => (s.dates || []).includes(preferDate));
        if (match?.topics?.length) {
          setTopics(match.topics);
        } else if (summaries[0]?.topics?.length) {
          setTopics(summaries[0].topics);
        }
        return;
      }

      // Prefill topics from the most recent saved summary when available
      if (summaries.length > 0) {
        const latest = summaries[0];
        if (latest.topics?.length) {
          setTopics(latest.topics);
        }
        if (latest.dates?.length) {
          setSelectedDates(latest.dates);
        }
      }
    } catch {
      setDates([]);
    }
  }

  function toggleDate(date) {
    setSelectedDates((prev) =>
      prev.includes(date) ? prev.filter((d) => d !== date) : [...prev, date]
    );
  }

  function toggleTopic(title) {
    setSelectedTopics((prev) =>
      prev.includes(title) ? prev.filter((t) => t !== title) : [...prev, title]
    );
  }

  async function handleDetect() {
    if (!activeChat || selectedDates.length === 0) return;
    setIsDetecting(true);
    setError("");
    try {
      const result = await detectTopics(activeChat, selectedDates, selectedLLM);
      setTopics(result.topics);
    } catch (err) {
      setError(err.response?.data?.detail || "Topic detection failed");
    }
    setIsDetecting(false);
  }

  async function handleGenerate() {
    if (!activeChat || selectedDates.length === 0 || selectedTopics.length === 0) return;
    setIsGenerating(true);
    setError("");
    try {
      const mapPayload = {};
      for (const [name, vid] of Object.entries(speakerVoiceMap)) {
        if (vid !== "" && vid != null && !Number.isNaN(Number(vid))) {
          mapPayload[name] = Number(vid);
        }
      }
      const result = await generateAudio(
        activeChat,
        selectedDates,
        selectedTopics,
        selectedLLM,
        ttsEngine,
        Object.keys(mapPayload).length ? mapPayload : undefined,
      );
      setGeneratedAudio(result);
      const hist = await getGenerationHistory();
      setHistory(hist);
    } catch (err) {
      setError(err.response?.data?.detail || "Generation failed");
    }
    setIsGenerating(false);
  }

  function formatDate(ds) {
    const d = new Date(ds + "T00:00:00");
    return d.toLocaleDateString("en-US", { month: "short", day: "numeric" });
  }

  return (
    <div className="max-w-5xl mx-auto space-y-8">
      <div>
        <h2 className="text-2xl font-bold" style={{ color: "var(--color-text-primary)" }}>
          Generate Debate
        </h2>
        <p className="text-sm mt-1" style={{ color: "var(--color-text-muted)" }}>
          Select dates, detect topics, and generate voiced debate audio
        </p>
      </div>

      {error && (
        <div className="rounded-xl border px-4 py-3 text-sm flex items-center gap-2"
          style={{ backgroundColor: "rgba(239,68,68,0.1)", borderColor: "var(--color-danger)", color: "var(--color-danger)" }}>
          <AlertCircle size={16} /> {error}
        </div>
      )}

      {/* Step 1: Select Chat */}
      <div className="rounded-2xl border p-6 space-y-4"
        style={{ backgroundColor: "var(--color-bg-card)", borderColor: "var(--color-border)" }}>
        <div className="flex items-center gap-2">
          <div className="w-7 h-7 rounded-lg flex items-center justify-center text-xs font-bold text-white"
            style={{ backgroundColor: "var(--color-accent)" }}>1</div>
          <h3 className="text-sm font-semibold" style={{ color: "var(--color-text-primary)" }}>
            Select Chat & Dates
          </h3>
        </div>

        {chats.length === 0 ? (
          <p className="text-sm" style={{ color: "var(--color-text-muted)" }}>
            No chats uploaded yet. Go to Chat Insights to upload.
          </p>
        ) : (
          <>
            <div className="flex flex-wrap gap-2">
              {chats.map((c) => (
                <button key={c.id} onClick={() => handleChatSelect(c.id)}
                  className="px-4 py-2 rounded-xl border text-sm transition-colors"
                  style={{
                    backgroundColor: activeChat === c.id ? "var(--color-bg-hover)" : "transparent",
                    borderColor: activeChat === c.id ? "var(--color-accent)" : "var(--color-border)",
                    color: "var(--color-text-primary)",
                  }}>
                  {c.filename}
                </button>
              ))}
            </div>

            {dates.length > 0 && (
              <div className="flex flex-wrap gap-2 pt-2">
                {dates.map((d) => (
                  <button key={d.date} onClick={() => toggleDate(d.date)}
                    className="px-3 py-1.5 rounded-lg border text-xs font-medium transition-colors"
                    style={{
                      backgroundColor: selectedDates.includes(d.date) ? "rgba(6,182,212,0.15)" : "transparent",
                      borderColor: selectedDates.includes(d.date) ? "var(--color-accent)" : "var(--color-border)",
                      color: selectedDates.includes(d.date) ? "var(--color-accent)" : "var(--color-text-secondary)",
                    }}>
                    {formatDate(d.date)} ({d.message_count})
                  </button>
                ))}
              </div>
            )}
          </>
        )}
      </div>

      {/* Step 2: Detect Topics */}
      <div className="rounded-2xl border p-6 space-y-4"
        style={{ backgroundColor: "var(--color-bg-card)", borderColor: "var(--color-border)" }}>
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="w-7 h-7 rounded-lg flex items-center justify-center text-xs font-bold text-white"
              style={{ backgroundColor: "var(--color-purple)" }}>2</div>
            <h3 className="text-sm font-semibold" style={{ color: "var(--color-text-primary)" }}>
              Detect & Select Topics
            </h3>
          </div>
          <button onClick={handleDetect}
            disabled={selectedDates.length === 0 || isDetecting}
            className="flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold text-white transition-all disabled:opacity-40"
            style={{ background: "linear-gradient(135deg, var(--color-accent), var(--color-purple))" }}>
            {isDetecting ? (
              <><div className="w-3 h-3 rounded-full border-2 border-white border-t-transparent animate-spin" /> Detecting...</>
            ) : (
              <><Sparkles size={14} /> Detect Topics</>
            )}
          </button>
        </div>

        {topics.length > 0 && (
          <div className="space-y-2">
            {topics.map((t) => {
              const sel = selectedTopics.includes(t.title);
              return (
                <div key={t.title} onClick={() => toggleTopic(t.title)}
                  className="rounded-xl border p-4 cursor-pointer transition-all"
                  style={{
                    backgroundColor: sel ? "rgba(139,92,246,0.08)" : "var(--color-bg-input)",
                    borderColor: sel ? "var(--color-purple)" : "var(--color-border)",
                  }}>
                  <div className="flex items-start justify-between">
                    <div>
                      <p className="text-sm font-semibold" style={{ color: "var(--color-text-primary)" }}>
                        {t.title}
                      </p>
                      <div className="text-sm mt-1 leading-relaxed prose-summary" style={{ color: "var(--color-text-muted)" }}>
                        <Markdown
                          components={{
                            p: ({ children }) => <p className="mb-2 last:mb-0 leading-relaxed">{children}</p>,
                            strong: ({ children }) => <strong className="font-semibold" style={{ color: "var(--color-text-primary)" }}>{children}</strong>,
                            ul: ({ children }) => <ul className="list-disc pl-5 mb-2 space-y-1">{children}</ul>,
                            ol: ({ children }) => <ol className="list-decimal pl-5 mb-2 space-y-1">{children}</ol>,
                            h1: ({ children }) => <h4 className="font-semibold mt-2 mb-1" style={{ color: "var(--color-text-primary)" }}>{children}</h4>,
                            h2: ({ children }) => <h4 className="font-semibold mt-2 mb-1" style={{ color: "var(--color-text-primary)" }}>{children}</h4>,
                            h3: ({ children }) => <h4 className="font-semibold mt-2 mb-1" style={{ color: "var(--color-text-primary)" }}>{children}</h4>,
                          }}
                        >
                          {t.summary}
                        </Markdown>
                      </div>
                      {t.speakers.length > 0 && (
                        <div className="flex gap-1.5 mt-2">
                          {t.speakers.map((s) => (
                            <span key={s} className="text-xs px-2 py-0.5 rounded-full"
                              style={{ backgroundColor: "var(--color-bg-hover)", color: "var(--color-text-secondary)" }}>
                              {s}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                    <div className="w-5 h-5 rounded-md border-2 flex items-center justify-center flex-shrink-0"
                      style={{
                        borderColor: sel ? "var(--color-purple)" : "var(--color-border)",
                        backgroundColor: sel ? "var(--color-purple)" : "transparent",
                      }}>
                      {sel && <span className="text-white text-xs font-bold">✓</span>}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Step 3: Configure & Generate */}
      <div className="rounded-2xl border p-6 space-y-4"
        style={{ backgroundColor: "var(--color-bg-card)", borderColor: "var(--color-border)" }}>
        <div className="flex items-center gap-2">
          <div className="w-7 h-7 rounded-lg flex items-center justify-center text-xs font-bold text-white"
            style={{ backgroundColor: "var(--color-success)" }}>3</div>
          <h3 className="text-sm font-semibold" style={{ color: "var(--color-text-primary)" }}>
            Configure & Generate
          </h3>
        </div>

        <div className="grid grid-cols-2 gap-4">
          <ModelSelector
            label="LLM Model"
            value={selectedLLM}
            onChange={setSelectedLLM}
            options={models.map((m) => ({ value: m.name, label: `${m.name} (${m.size})` }))}
          />
          <ModelSelector
            label="TTS Engine"
            value={ttsEngine}
            onChange={setTtsEngine}
            options={availableTtsEngines.map((e) => ({
              value: e,
              label: engineLabel(e),
            }))}
          />
        </div>

        {chatSpeakers.length > 0 && (
          <div className="space-y-3 rounded-xl border p-4"
            style={{ backgroundColor: "var(--color-bg-input)", borderColor: "var(--color-border)" }}>
            <p className="text-xs font-semibold" style={{ color: "var(--color-text-secondary)" }}>
              Speaker → voice profile (from your selected dates)
            </p>
            {voiceProfiles.length === 0 ? (
              <p className="text-xs" style={{ color: "var(--color-text-muted)" }}>
                No voice profiles yet. Add voices in Voice Lab, then assign them here.
              </p>
            ) : (
              <div className="space-y-2">
                {chatSpeakers.map((spName) => (
                  <div key={spName} className="flex flex-col sm:flex-row sm:items-center gap-2 sm:gap-4">
                    <span className="text-sm font-medium min-w-[140px] truncate" style={{ color: "var(--color-text-primary)" }} title={spName}>
                      {spName}
                    </span>
                    <select
                      value={speakerVoiceMap[spName] ?? ""}
                      onChange={(e) => {
                        const v = e.target.value;
                        setSpeakerVoiceMap((prev) => ({
                          ...prev,
                          [spName]: v === "" ? "" : Number(v),
                        }));
                      }}
                      className="flex-1 rounded-xl border px-3 py-2 text-sm outline-none max-w-md"
                      style={{
                        backgroundColor: "var(--color-bg-card)",
                        borderColor: "var(--color-border)",
                        color: "var(--color-text-primary)",
                      }}
                    >
                      <option value="">Auto (match name to profile)</option>
                      {voiceProfiles.map((v) => (
                        <option key={v.id} value={v.id}>
                          {v.name} ({engineLabel(v.engine)})
                        </option>
                      ))}
                    </select>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* TTS Model Status */}
        <div className={`grid gap-3 ${availableTtsEngines.includes("voicebox") ? "grid-cols-1 md:grid-cols-3" : "grid-cols-2"}`}>
          {[
            { key: "xtts", label: "XTTS v2" },
            { key: "styletts2", label: "StyleTTS2" },
            ...(availableTtsEngines.includes("voicebox") ? [{ key: "voicebox", label: "Voice Box" }] : []),
          ].map(({ key, label }) => {
            const st = ttsStatus[key];
            const loaded = st?.loaded;
            const loading = loadingEngine === key;
            const hasError = st?.error;
            return (
              <div key={key} className="rounded-xl border p-3 flex items-center justify-between"
                style={{ backgroundColor: "var(--color-bg-input)", borderColor: loaded ? "var(--color-success)" : "var(--color-border)" }}>
                <div className="flex items-center gap-2">
                  {loaded ? (
                    <CheckCircle2 size={16} style={{ color: "var(--color-success)" }} />
                  ) : hasError ? (
                    <XCircle size={16} style={{ color: "var(--color-danger)" }} />
                  ) : (
                    <div className="w-4 h-4 rounded-full" style={{ backgroundColor: "var(--color-text-muted)", opacity: 0.3 }} />
                  )}
                  <div>
                    <p className="text-xs font-semibold" style={{ color: "var(--color-text-primary)" }}>{label}</p>
                    <p className="text-xs" style={{ color: loaded ? "var(--color-success)" : hasError ? "var(--color-danger)" : "var(--color-text-muted)" }}>
                      {loaded
                        ? key === "voicebox"
                          ? `Ready (${st.loaded_sub_engine || "qwen"})`
                          : `Ready (${st.device})`
                        : hasError
                        ? "Error — click to retry"
                        : key === "voicebox" && st?.available === false
                        ? "Install VoiceBox deps"
                        : "Not loaded"}
                    </p>
                  </div>
                </div>
                {!loaded && (
                  <button onClick={() => handleLoadEngine(key)} disabled={loading}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-colors"
                    style={{ backgroundColor: "var(--color-bg-hover)", color: "var(--color-accent)" }}>
                    {loading ? (
                      <><Loader size={12} className="animate-spin" /> Loading...</>
                    ) : (
                      <><Download size={12} /> Load Model</>
                    )}
                  </button>
                )}
              </div>
            );
          })}
        </div>

        <button onClick={handleGenerate}
          disabled={selectedTopics.length === 0 || isGenerating}
          className="w-full flex items-center justify-center gap-3 py-3.5 rounded-xl text-sm font-bold text-white transition-all disabled:opacity-40"
          style={{ background: "linear-gradient(135deg, var(--color-accent), var(--color-purple))" }}>
          {isGenerating ? (
            <>
              <div className="w-5 h-5 rounded-full border-2 border-white border-t-transparent animate-spin" />
              Generating Debate Audio... This may take a few minutes
            </>
          ) : (
            <>
              <Play size={18} />
              Generate Debate Audio
            </>
          )}
        </button>
      </div>

      {generatedAudio && (
        <div className="space-y-3">
          <h3 className="text-sm font-semibold" style={{ color: "var(--color-text-secondary)" }}>
            Generated Audio
          </h3>
          <AudioPlayer src={generatedAudio.audio_url} title={generatedAudio.title} />
          <p className="text-xs" style={{ color: "var(--color-text-muted)" }}>
            Duration: {Math.floor(generatedAudio.duration_seconds / 60)}m {Math.floor(generatedAudio.duration_seconds % 60)}s
          </p>
        </div>
      )}

      {history.length > 0 && (
        <div className="space-y-3">
          <div className="flex items-center gap-2">
            <History size={16} style={{ color: "var(--color-text-muted)" }} />
            <h3 className="text-sm font-semibold" style={{ color: "var(--color-text-secondary)" }}>
              Previous Generations
            </h3>
          </div>
          <div className="space-y-2">
            {history.map((h) => (
              <div key={h.id} className="rounded-xl border p-4"
                style={{ backgroundColor: "var(--color-bg-card)", borderColor: "var(--color-border)" }}>
                <div className="flex items-center justify-between mb-3">
                  <p className="text-sm font-medium" style={{ color: "var(--color-text-primary)" }}>
                    {h.title}
                  </p>
                  <span className="text-xs flex items-center gap-1" style={{ color: "var(--color-text-muted)" }}>
                    <Clock size={11} />
                    {new Date(h.created_at).toLocaleDateString()}
                  </span>
                </div>
                <AudioPlayer src={h.audio_url} />
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
