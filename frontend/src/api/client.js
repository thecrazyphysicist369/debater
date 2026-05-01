import axios from "axios";

function resolveApiBaseUrl() {
  if (import.meta.env.VITE_API_BASE_URL) {
    return import.meta.env.VITE_API_BASE_URL;
  }
  const host = window.location.hostname;
  const port = window.location.port;
  // When running under Vite dev server, use proxy path.
  if ((host === "localhost" || host === "127.0.0.1") && port === "3000") {
    return "/api";
  }
  // Fallback for static/prod hosting where proxy is not available.
  return "http://localhost:8000/api";
}

const api = axios.create({
  baseURL: resolveApiBaseUrl(),
  timeout: 300000,
});

export async function uploadChat(file) {
  const form = new FormData();
  form.append("file", file);
  const { data } = await api.post("/chats/upload", form);
  return data;
}

export async function listChats() {
  const { data } = await api.get("/chats/");
  return data;
}

export async function getChatDates(chatId) {
  const { data } = await api.get(`/chats/${chatId}/dates`);
  return data;
}

export async function getChatMessages(chatId, date) {
  const params = date ? { date } : {};
  const { data } = await api.get(`/chats/${chatId}/messages`, { params });
  return data;
}

export async function deleteChat(chatId) {
  const { data } = await api.delete(`/chats/${chatId}`);
  return data;
}

export async function detectTopics(chatId, dates, model) {
  const { data } = await api.post("/topics/detect", {
    chat_id: chatId,
    dates,
    model,
  });
  return data;
}

export async function listModels() {
  const { data } = await api.get("/models/");
  return data;
}

export async function listVoices() {
  const { data } = await api.get("/voices/");
  return data;
}

export async function createVoice(name, engine, file) {
  const form = new FormData();
  form.append("name", name);
  form.append("engine", engine);
  form.append("file", file);
  const { data } = await api.post("/voices/", form);
  return data;
}

export async function deleteVoice(voiceId) {
  const { data } = await api.delete(`/voices/${voiceId}`);
  return data;
}

export async function previewVoice(voiceId, text) {
  const form = new FormData();
  form.append("text", text);
  const { data } = await api.post(`/voices/${voiceId}/preview`, form);
  return data;
}

export async function generateAudio(chatId, dates, topics, llmModel, ttsEngine) {
  const { data } = await api.post("/generate/", {
    chat_id: chatId,
    dates,
    topics,
    llm_model: llmModel,
    tts_engine: ttsEngine,
  });
  return data;
}

export async function getGenerationHistory() {
  const { data } = await api.get("/generate/history");
  return data;
}

export async function getTtsStatus() {
  const { data } = await api.get("/models/tts/status");
  return data;
}

export async function loadTtsModel(engine) {
  const { data } = await api.post(`/models/tts/load/${engine}`);
  return data;
}
