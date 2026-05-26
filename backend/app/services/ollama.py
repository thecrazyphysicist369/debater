import httpx
import json
from ..config import OLLAMA_BASE_URL


async def list_models() -> list[dict]:
    """
    Ollama /api/tags: each entry usually has "name", but some clients/versions use "model".
    Never raise — the models router must return 200 with an (possibly empty) list.
    """
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            resp = await client.get(f"{OLLAMA_BASE_URL}/api/tags")
            resp.raise_for_status()
            data = resp.json()
            out: list[dict] = []
            for m in data.get("models", []):
                if not isinstance(m, dict):
                    continue
                name = m.get("name") or m.get("model")
                if not name:
                    continue
                out.append(
                    {
                        "name": name,
                        "size": _format_size(m.get("size", 0)),
                        "modified_at": str(m.get("modified_at", "") or ""),
                    }
                )
            return out
        except Exception:
            # Network errors, malformed JSON, or unexpected tags payload — never crash callers.
            return []


async def generate(model: str, prompt: str, system: str = "") -> str:
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
    }
    if system:
        payload["system"] = system

    async with httpx.AsyncClient(timeout=300.0) as client:
        resp = await client.post(f"{OLLAMA_BASE_URL}/api/generate", json=payload)
        resp.raise_for_status()
        return resp.json().get("response", "")


async def detect_topics(model: str, chat_text: str) -> list[dict]:
    system_prompt = (
        "You are a chat analyst. Given a WhatsApp group conversation, identify the distinct "
        "topics/debates discussed. For each topic, provide a short title, a 1-2 sentence summary, "
        "the speakers involved, and roughly how many messages relate to it.\n\n"
        "Return ONLY valid JSON as an array of objects with keys: "
        '"title", "summary", "speakers" (array of names), "message_count" (integer estimate).\n'
        "Do not include any text outside the JSON array."
    )

    raw = await generate(model, f"Analyze this chat and find debate topics:\n\n{chat_text}", system_prompt)

    start = raw.find("[")
    end = raw.rfind("]") + 1
    if start == -1 or end == 0:
        return [{"title": "General Discussion", "summary": raw[:200], "speakers": [], "message_count": 0}]

    try:
        return json.loads(raw[start:end])
    except json.JSONDecodeError:
        return [{"title": "General Discussion", "summary": raw[:200], "speakers": [], "message_count": 0}]


async def clean_script(model: str, chat_text: str) -> str:
    system_prompt = (
        "You are a script editor. Given raw WhatsApp messages, clean them up for text-to-speech reading.\n"
        "Rules:\n"
        "- Fix typos and grammar but preserve the original meaning and tone\n"
        "- Keep it conversational and natural\n"
        "- Preserve each speaker's turn with the format: SPEAKER_NAME: their cleaned text\n"
        "- Remove emojis, links, and media references\n"
        "- Expand common abbreviations (brb, imo, tbh, etc.)\n"
        "- Do NOT add any commentary, just output the cleaned script\n"
    )

    return await generate(model, f"Clean up this chat for voice reading:\n\n{chat_text}", system_prompt)


def _format_size(size_bytes: int) -> str:
    if size_bytes == 0:
        return "unknown"
    gb = size_bytes / (1024 ** 3)
    if gb >= 1:
        return f"{gb:.1f} GB"
    mb = size_bytes / (1024 ** 2)
    return f"{mb:.0f} MB"
