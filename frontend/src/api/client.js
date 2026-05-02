import axios from "axios";

/** Same text as backend `DEFAULT_VOICE_PREVIEW_TEXT` — Voice Lab preview line. */
export const VOICE_PREVIEW_TEXT = `English:
"The problem isn't the policy itself — it's the complete absence of accountability. You can design the most brilliant scheme on paper, but if there's no mechanism to measure outcomes, no one to answer when it fails, then what exactly are we celebrating? Three years in, and we still don't have a single credible report on ground impact. That's not governance — that's theatre."

Hindi:
"देखिए, मैं यह नहीं कह रहा कि इरादा गलत था — इरादा शायद सही था। लेकिन नीयत और नतीजे में फ़र्क होता है। जब किसान अभी भी कर्ज़ में डूबा है, जब बेरोज़गारी के आंकड़े छुपाए जा रहे हैं, तो यह भाषण किसके काम का है? ज़मीनी हक़ीक़त यह है कि आम आदमी आज भी वहीं खड़ा है जहाँ दस साल पहले था।"

Hinglish:
"Yaar, main samajh sakta hoon ki intentions theek the — but bhai, intentions se kya hota hai? At the end of the day, results matter. Aur results kya hain? Unemployment up, inflation up, aur rupee ka haal toh mat poochho. Phir bhi log bolte hain 'give it more time' — kitna time yaar? Hum log tab tak wait karein jab tak next election aa jaaye? That's not an argument, that's just deflection."`;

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
