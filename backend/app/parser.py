import re
from datetime import datetime
from dataclasses import dataclass

SYSTEM_KEYWORDS = [
    "joined using this group",
    "was added",
    "left",
    "removed",
    "changed the subject",
    "changed this group",
    "changed the group",
    "created group",
    "turned on admin approval",
    "you added",
    "added you",
    "you're now an admin",
    "you are now an admin",
    "messages and calls are end-to-end encrypted",
    "disappeared",
    "media omitted",
    "image omitted",
    "video omitted",
    "audio omitted",
    "sticker omitted",
    "document omitted",
    "contact card omitted",
    "gif omitted",
    "deleted this message",
    "this message was deleted",
    "you deleted this message",
    "waiting for this message",
]

PATTERN_12H = re.compile(
    r"^\[?(\d{1,2}/\d{1,2}/\d{2,4}),?\s+(\d{1,2}:\d{2}(?::\d{2})?\s*[aApP][mM])\]?\s*(?:[-–]\s*)?(.+?):\s(.+)",
)
PATTERN_24H = re.compile(
    r"^\[?(\d{1,2}/\d{1,2}/\d{2,4}),?\s+(\d{1,2}:\d{2}(?::\d{2})?)\]?\s*(?:[-–]\s*)?(.+?):\s(.+)",
)

DATE_FORMATS_12H = [
    "%d/%m/%Y %I:%M:%S %p",
    "%d/%m/%Y %I:%M %p",
    "%d/%m/%y %I:%M:%S %p",
    "%d/%m/%y %I:%M %p",
    "%m/%d/%Y %I:%M:%S %p",
    "%m/%d/%Y %I:%M %p",
    "%m/%d/%y %I:%M:%S %p",
    "%m/%d/%y %I:%M %p",
]

DATE_FORMATS_24H = [
    "%d/%m/%Y %H:%M:%S",
    "%d/%m/%Y %H:%M",
    "%d/%m/%y %H:%M:%S",
    "%d/%m/%y %H:%M",
    "%m/%d/%Y %H:%M:%S",
    "%m/%d/%Y %H:%M",
    "%m/%d/%y %H:%M:%S",
    "%m/%d/%y %H:%M",
]


@dataclass
class ParsedMessage:
    timestamp: datetime
    date_key: str
    speaker: str
    content: str


def _is_system_message(text: str) -> bool:
    lower = text.lower()
    return any(kw in lower for kw in SYSTEM_KEYWORDS)


def _normalize_line(line: str) -> str:
    # WhatsApp exports can include invisible unicode markers and narrow spaces.
    return (
        line.replace("\ufeff", "")
        .replace("\u200e", "")
        .replace("\u200f", "")
        .replace("\u202f", " ")
        .replace("\u2068", "")
        .replace("\u2069", "")
        .strip()
    )


def _parse_datetime(date_str: str, time_str: str, is_12h: bool) -> datetime | None:
    combined = f"{date_str} {time_str.strip()}"
    formats = DATE_FORMATS_12H if is_12h else DATE_FORMATS_24H
    for fmt in formats:
        try:
            return datetime.strptime(combined, fmt)
        except ValueError:
            continue
    return None


def parse_whatsapp_chat(content: str) -> list[ParsedMessage]:
    lines = content.splitlines()
    messages: list[ParsedMessage] = []
    current_msg: ParsedMessage | None = None

    for raw_line in lines:
        line = _normalize_line(raw_line)
        if not line:
            continue
        matched = False

        for pattern, is_12h in [(PATTERN_12H, True), (PATTERN_24H, False)]:
            m = pattern.match(line)
            if m:
                date_str, time_str, speaker, text = m.groups()

                if _is_system_message(text):
                    matched = True
                    break

                ts = _parse_datetime(date_str, time_str, is_12h)
                if ts is None:
                    continue

                if current_msg is not None:
                    messages.append(current_msg)

                current_msg = ParsedMessage(
                    timestamp=ts,
                    date_key=ts.strftime("%Y-%m-%d"),
                    speaker=speaker.strip(),
                    content=text.strip(),
                )
                matched = True
                break

        if not matched and current_msg is not None:
            current_msg.content += "\n" + line

    if current_msg is not None:
        messages.append(current_msg)

    return messages


def get_date_summaries(messages: list[ParsedMessage]) -> list[dict]:
    from collections import Counter, defaultdict

    by_date: dict[str, list[ParsedMessage]] = defaultdict(list)
    for msg in messages:
        by_date[msg.date_key].append(msg)

    summaries = []
    for date_key in sorted(by_date.keys()):
        day_msgs = by_date[date_key]
        speaker_counts = Counter(m.speaker for m in day_msgs)
        top_contributors = [
            {"name": name, "count": count}
            for name, count in speaker_counts.most_common(5)
        ]
        summaries.append({
            "date": date_key,
            "message_count": len(day_msgs),
            "contributors": top_contributors,
        })

    return summaries
