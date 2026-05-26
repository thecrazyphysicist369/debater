import { useState, useEffect } from "react";
import { Upload, Search, Trash2, MessageSquare, Sparkles } from "lucide-react";
import FileUpload from "../components/FileUpload";
import DateCard from "../components/DateCard";
import ModelSelector from "../components/ModelSelector";
import {
  uploadChat, listChats, getChatDates, deleteChat, detectTopics, listModels,
} from "../api/client";

export default function Dashboard() {
  const [chats, setChats] = useState([]);
  const [activeChat, setActiveChat] = useState(null);
  const [dates, setDates] = useState([]);
  const [selectedDates, setSelectedDates] = useState([]);
  const [isUploading, setIsUploading] = useState(false);
  const [models, setModels] = useState([]);
  const [selectedModel, setSelectedModel] = useState("");
  const [topics, setTopics] = useState({});
  const [selectedTopics, setSelectedTopics] = useState([]);
  const [isDetecting, setIsDetecting] = useState(false);
  const [error, setError] = useState("");
  const [modelsHint, setModelsHint] = useState("");

  useEffect(() => {
    loadInitialData();
  }, []);

  function normalizeOllamaModels(modelData) {
    if (!modelData || typeof modelData !== "object") return [];
    const raw = modelData.ollama_models ?? modelData.ollamaModels;
    return Array.isArray(raw) ? raw : [];
  }

  async function loadInitialData() {
    setModelsHint("");
    try {
      const chatList = await listChats();
      setChats(chatList);
    } catch {
      /* backend might not be ready */
    }
    try {
      const modelData = await listModels();
      const list = normalizeOllamaModels(modelData);
      if (list.length > 0) {
        setModels(list);
        setSelectedModel(list[0].name ?? "");
      } else {
        setModels([]);
        setSelectedModel("");
        setModelsHint(
          "No Ollama models returned. Ensure Ollama is running and the backend can reach it " +
            "(same machine: default is http://127.0.0.1:11434 — set OLLAMA_BASE_URL if needed)."
        );
      }
    } catch (err) {
      setModels([]);
      setSelectedModel("");
      setModelsHint(
        err.response?.data?.detail ||
          err.message ||
          "Could not load /api/models/. Is the backend running?"
      );
    }
  }

  async function handleUpload(file) {
    setIsUploading(true);
    setError("");
    try {
      const result = await uploadChat(file);
      setActiveChat(result.chat_id);
      setDates(result.dates);
      setSelectedDates([]);
      setTopics({});
      setSelectedTopics([]);
      const chatList = await listChats();
      setChats(chatList);
    } catch (err) {
      setError(err.response?.data?.detail || "Upload failed");
    }
    setIsUploading(false);
  }

  async function handleSelectChat(chatId) {
    setActiveChat(chatId);
    setSelectedDates([]);
    setTopics({});
    setSelectedTopics([]);
    try {
      const d = await getChatDates(chatId);
      setDates(d);
    } catch {
      setDates([]);
    }
  }

  async function handleDeleteChat(chatId) {
    await deleteChat(chatId);
    setChats(chats.filter((c) => c.id !== chatId));
    if (activeChat === chatId) {
      setActiveChat(null);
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

  async function handleDetectTopics() {
    if (!activeChat || selectedDates.length === 0 || !selectedModel) return;
    setIsDetecting(true);
    setError("");
    try {
      const result = await detectTopics(activeChat, selectedDates, selectedModel);
      const grouped = {};
      for (const d of selectedDates) {
        grouped[d] = result.topics;
      }
      setTopics(grouped);
    } catch (err) {
      setError(err.response?.data?.detail || "Topic detection failed. Is Ollama running?");
    }
    setIsDetecting(false);
  }

  const totalMessages = dates.reduce((sum, d) => sum + d.message_count, 0);
  const uniqueSpeakers = [...new Set(dates.flatMap((d) => d.contributors.map((c) => c.name)))];

  return (
    <div className="max-w-6xl mx-auto space-y-8">
      <div>
        <h2 className="text-2xl font-bold" style={{ color: "var(--color-text-primary)" }}>
          Dashboard
        </h2>
        <p className="text-sm mt-1" style={{ color: "var(--color-text-muted)" }}>
          Upload a WhatsApp chat export and explore debates by date
        </p>
      </div>

      {error && (
        <div className="rounded-xl border px-4 py-3 text-sm"
          style={{ backgroundColor: "rgba(239,68,68,0.1)", borderColor: "var(--color-danger)", color: "var(--color-danger)" }}>
          {error}
        </div>
      )}

      <FileUpload onUpload={handleUpload} isLoading={isUploading} />

      {chats.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold mb-3" style={{ color: "var(--color-text-secondary)" }}>
            Uploaded Chats
          </h3>
          <div className="flex flex-wrap gap-2">
            {chats.map((c) => (
              <button
                key={c.id}
                onClick={() => handleSelectChat(c.id)}
                className="flex items-center gap-2 px-4 py-2 rounded-xl border text-sm transition-colors"
                style={{
                  backgroundColor: activeChat === c.id ? "var(--color-bg-hover)" : "var(--color-bg-card)",
                  borderColor: activeChat === c.id ? "var(--color-accent)" : "var(--color-border)",
                  color: "var(--color-text-primary)",
                }}
              >
                <MessageSquare size={14} />
                {c.filename}
                <span className="text-xs" style={{ color: "var(--color-text-muted)" }}>
                  ({c.total_messages})
                </span>
                <span
                  onClick={(e) => { e.stopPropagation(); handleDeleteChat(c.id); }}
                  className="ml-1 opacity-50 hover:opacity-100 transition-opacity"
                  style={{ color: "var(--color-danger)" }}
                >
                  <Trash2 size={12} />
                </span>
              </button>
            ))}
          </div>
        </div>
      )}

      {dates.length > 0 && (
        <>
          <div className="grid grid-cols-3 gap-4">
            <div className="rounded-xl border p-4"
              style={{ backgroundColor: "var(--color-bg-card)", borderColor: "var(--color-border)" }}>
              <p className="text-xs font-medium" style={{ color: "var(--color-text-muted)" }}>Total Messages</p>
              <p className="text-2xl font-bold mt-1" style={{ color: "var(--color-accent)" }}>
                {totalMessages.toLocaleString()}
              </p>
            </div>
            <div className="rounded-xl border p-4"
              style={{ backgroundColor: "var(--color-bg-card)", borderColor: "var(--color-border)" }}>
              <p className="text-xs font-medium" style={{ color: "var(--color-text-muted)" }}>Date Range</p>
              <p className="text-2xl font-bold mt-1" style={{ color: "var(--color-purple)" }}>
                {dates.length} days
              </p>
            </div>
            <div className="rounded-xl border p-4"
              style={{ backgroundColor: "var(--color-bg-card)", borderColor: "var(--color-border)" }}>
              <p className="text-xs font-medium" style={{ color: "var(--color-text-muted)" }}>Participants</p>
              <p className="text-2xl font-bold mt-1" style={{ color: "var(--color-success)" }}>
                {uniqueSpeakers.length}
              </p>
            </div>
          </div>

          <div className="flex items-end gap-4">
            <div className="flex-1">
              <ModelSelector
                label="LLM Model (Ollama)"
                value={selectedModel}
                onChange={setSelectedModel}
                options={models.map((m) => ({ value: m.name, label: `${m.name} (${m.size})` }))}
              />
            </div>
            <button
              onClick={handleDetectTopics}
              disabled={selectedDates.length === 0 || isDetecting || !selectedModel}
              className="flex items-center gap-2 px-6 py-2.5 rounded-xl text-sm font-semibold text-white transition-all disabled:opacity-40"
              style={{ background: "linear-gradient(135deg, var(--color-accent), var(--color-purple))" }}
            >
              {isDetecting ? (
                <>
                  <div className="w-4 h-4 rounded-full border-2 border-white border-t-transparent animate-spin" />
                  Detecting...
                </>
              ) : (
                <>
                  <Sparkles size={16} />
                  Detect Topics ({selectedDates.length} {selectedDates.length === 1 ? "date" : "dates"})
                </>
              )}
            </button>
          </div>
          {modelsHint && (
            <p className="text-xs mt-2 px-1 leading-relaxed" style={{ color: "var(--color-text-muted)" }}>
              {modelsHint}
            </p>
          )}

          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold" style={{ color: "var(--color-text-secondary)" }}>
                Dates ({dates.length})
              </h3>
              {selectedDates.length > 0 && (
                <span className="text-xs px-3 py-1 rounded-full"
                  style={{ backgroundColor: "rgba(6,182,212,0.15)", color: "var(--color-accent)" }}>
                  {selectedDates.length} selected
                </span>
              )}
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
              {dates.map((d) => (
                <DateCard
                  key={d.date}
                  date={d.date}
                  messageCount={d.message_count}
                  contributors={d.contributors}
                  isSelected={selectedDates.includes(d.date)}
                  onToggle={() => toggleDate(d.date)}
                  topics={topics[d.date]}
                  selectedTopics={selectedTopics}
                  onTopicToggle={toggleTopic}
                />
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
