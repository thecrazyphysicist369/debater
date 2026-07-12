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
        "topics or debates that were discussed.\n\n"
        "For EACH topic, write a cohesive plain-text paragraph (not bullet points, not markdown) "
        "that covers:\n"
        "1) the general subject of discussion,\n"
        "2) how the conversation evolved and which directions it took, and\n"
        "3) which participants argued which sides or positions.\n"
        "The paragraph should be readable on its own as a chat insight summary "
        "(about 4–8 sentences). Do NOT use markdown (no # headings, no * or ** emphasis, "
        "no bullet lists) — plain prose only inside the summary string.\n\n"
        "Also provide a short title, the speakers involved, and a rough message count.\n\n"
        "Return ONLY valid JSON as an array of objects with keys: "
        '"title" (string), "summary" (paragraph string), "speakers" (array of names), '
        '"message_count" (integer estimate).\n'
        "Do not include any text outside the JSON array."
    )

    raw = await generate(
        model,
        f"Analyze this chat and write paragraphed topic summaries:\n\n{chat_text}",
        system_prompt,
    )
    text = (raw or "").strip()
    if not text:
        raise RuntimeError(
            "The LLM returned an empty response. Check that Ollama is running and the selected model is pulled."
        )

    topics = _parse_topics_payload(text)
    if topics:
        return topics

    # Model returned prose instead of JSON — keep it as a single summary rather than failing.
    return [{
        "title": "General Discussion",
        "summary": text[:4000],
        "speakers": [],
        "message_count": 0,
    }]


def _parse_topics_payload(text: str) -> list[dict] | None:
    """Extract a JSON topic array from model output. Returns None if unusable."""
    start = text.find("[")
    end = text.rfind("]") + 1
    if start == -1 or end == 0:
        return None

    chunk = text[start:end]
    candidates = [chunk]
    # Common LLM slip: trailing commas before ] or }
    candidates.append(chunk.replace(",]", "]").replace(",}", "}"))

    for candidate in candidates:
        try:
            data = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if not isinstance(data, list) or not data:
            continue
        cleaned = []
        for item in data:
            if not isinstance(item, dict):
                continue
            summary = str(item.get("summary") or "").strip()
            title = str(item.get("title") or "Untitled").strip() or "Untitled"
            if not summary:
                continue
            speakers = item.get("speakers") or []
            if not isinstance(speakers, list):
                speakers = []
            cleaned.append({
                "title": title,
                "summary": summary,
                "speakers": [str(s) for s in speakers],
                "message_count": int(item.get("message_count") or 0),
            })
        if cleaned:
            return cleaned
    return None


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
