import axios from "axios";

/** Preview scripts (must match backend `config.py`). */
export const VOICE_PREVIEW_TEXT_EN =
  "The problem isn't the policy itself — it's the complete absence of accountability. " +
  "You can design the most brilliant scheme on paper, but if there's no mechanism to measure outcomes, " +
  "no one to answer when it fails, then what exactly are we celebrating? Three years in, and we still " +
  "don't have a single credible report on ground impact. That's not governance — that's theatre.";

export const VOICE_PREVIEW_TEXT_HI =
  "देखिए, मैं यह नहीं कह रहा कि इरादा गलत था — इरादा शायद सही था। लेकिन नीयत और नतीजे में फ़र्क होता है। " +
  "जब किसान अभी भी कर्ज़ में डूबा है, जब बेरोज़गारी के आंकड़े छुपाए जा रहे हैं, तो यह भाषण किसके काम का है? " +
  "ज़मीनी हक़ीक़त यह है कि आम आदमी आज भी वहीं खड़ा है जहाँ दस साल पहले था।";

function resolveApiBaseUrl() {
  if (import.meta.env.VITE_API_BASE_URL) {
    return import.meta.env.VITE_API_BASE_URL;
  }
  if (typeof window === "undefined") {
    return "/api";
  }
  const host = window.location.hostname;
  const isLocal =
    host === "localhost" ||
    host === "127.0.0.1" ||
    host === "[::1]";
  // Any Vite dev port must use the proxy — not only :3000 — or /models never reaches the backend.
  if (isLocal && import.meta.env.DEV) {
    return "/api";
  }
  return "http://127.0.0.1:8000/api";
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

export async function getChatSpeakers(chatId, dates) {
  const params = new URLSearchParams();
  for (const d of dates || []) {
    params.append("dates", d);
  }
  const qs = params.toString();
  const url = qs ? `/chats/${chatId}/speakers?${qs}` : `/chats/${chatId}/speakers`;
  const { data } = await api.get(url);
  return data.speakers;
}

export async function deleteChat(chatId) {
  const { data } = await api.delete(`/chats/${chatId}`);
  return data;
}

export async function detectTopics(chatId, dates, model, { force = false } = {}) {
  const { data } = await api.post("/topics/detect", {
    chat_id: chatId,
    dates,
    model,
    force,
  });
  return data;
}

export async function getChatSummaries(chatId) {
  const { data } = await api.get(`/topics/summaries/${chatId}`);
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

export async function getVoiceDefaults() {
  const { data } = await api.get("/voices/defaults");
  return data;
}

export async function createVoice(
  name,
  engine,
  file,
  {
    previewLanguage = "en",
    creationMethod = "quick",
    optimizer,
    creationParams,
    synthesisParams,
    referenceText,
    referenceTextMode = "manual",
  } = {},
) {
  const form = new FormData();
  form.append("name", name);
  form.append("engine", engine);
  form.append("file", file);
  form.append("preview_language", (previewLanguage || "en").trim().toLowerCase());
  form.append("creation_method", creationMethod || "quick");
  if (optimizer) form.append("optimizer", optimizer);
  const engineKey =
    engine === "styletts2" ? "styletts2" : engine === "voicebox" ? "voicebox" : "xtts";
  if (creationParams && Object.keys(creationParams).length > 0) {
    form.append("creation_params_json", JSON.stringify({ [engineKey]: creationParams }));
  }
  if (synthesisParams && Object.keys(synthesisParams).length > 0) {
    form.append("synthesis_params_json", JSON.stringify({ [engineKey]: synthesisParams }));
  }
  if (engine === "voicebox") {
    if (referenceText) form.append("reference_text", referenceText);
    form.append("reference_text_mode", referenceTextMode || "manual");
  }
  const { data } = await api.post("/voices/", form);
  return data;
}

export async function transcribeVoiceSample(file, { language, whisperModel = "turbo" } = {}) {
  const form = new FormData();
  form.append("file", file);
  if (language) form.append("language", language);
  form.append("whisper_model", whisperModel);
  const { data } = await api.post("/voices/transcribe-sample", form, { timeout: 600000 });
  return data;
}

export async function getVoice(voiceId) {
  const { data } = await api.get(`/voices/${voiceId}`);
  return data;
}

export async function patchVoice(voiceId, body) {
  const { data } = await api.patch(`/voices/${voiceId}`, body);
  return data;
}

export async function regenerateVoicePreview(voiceId) {
  const { data } = await api.post(`/voices/${voiceId}/preview/regenerate`);
  return data;
}

export async function deleteVoice(voiceId) {
  const { data } = await api.delete(`/voices/${voiceId}`);
  return data;
}

export async function generateAudio(chatId, dates, topics, llmModel, ttsEngine, speakerVoiceMap) {
  const body = {
    chat_id: chatId,
    dates,
    topics,
    llm_model: llmModel,
    tts_engine: ttsEngine,
  };
  if (speakerVoiceMap && Object.keys(speakerVoiceMap).length > 0) {
    body.speaker_voice_map = speakerVoiceMap;
  }
  const { data } = await api.post("/generate/", body);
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

export async function getRuntimeLogs(limit = 200) {
  const { data } = await api.get("/models/runtime-logs", { params: { limit } });
  return data;
}

export async function clearRuntimeLogs() {
  const { data } = await api.delete("/models/runtime-logs");
  return data;
}

export async function getTtsLocations() {
  const { data } = await api.get("/models/tts/locations");
  return data;
}

export async function startOptimization(config) {
  const { data } = await api.post("/training/optimize", config);
  return data;
}

export async function startFinetune(config) {
  const { data } = await api.post("/training/finetune", config);
  return data;
}

export async function getTrainingStatus(jobId) {
  const { data } = await api.get(`/training/${jobId}/status`);
  return data;
}

export async function stopTraining(jobId) {
  const { data } = await api.post(`/training/${jobId}/stop`);
  return data;
}

export async function getActiveTraining() {
  const { data } = await api.get("/training/active");
  return data;
}
