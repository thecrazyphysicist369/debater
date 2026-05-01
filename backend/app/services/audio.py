import os
import numpy as np
import soundfile as sf
from pathlib import Path

SAMPLE_RATE = 24000
PAUSE_DURATION = 0.5


def create_pause(duration: float = PAUSE_DURATION, sr: int = SAMPLE_RATE) -> np.ndarray:
    return np.zeros(int(sr * duration), dtype=np.float32)


def stitch_audio_files(file_paths: list[str], output_path: str, pause_duration: float = PAUSE_DURATION) -> float:
    """Concatenate audio segments with pauses. Returns total duration in seconds."""
    segments = []
    pause = create_pause(pause_duration)

    for path in file_paths:
        if not os.path.exists(path):
            continue
        audio, sr = sf.read(path, dtype="float32")
        if sr != SAMPLE_RATE:
            import librosa
            audio = librosa.resample(audio, orig_sr=sr, target_sr=SAMPLE_RATE)
        segments.append(audio)
        segments.append(pause)

    if not segments:
        sf.write(output_path, np.zeros(SAMPLE_RATE, dtype=np.float32), SAMPLE_RATE)
        return 1.0

    full_audio = np.concatenate(segments)
    sf.write(output_path, full_audio, SAMPLE_RATE)
    return len(full_audio) / SAMPLE_RATE


def parse_script_to_segments(script: str) -> list[dict]:
    """Parse 'SPEAKER: text' formatted script into segments."""
    segments = []
    current_speaker = None
    current_text = []

    for line in script.strip().splitlines():
        line = line.strip()
        if not line:
            continue

        if ":" in line:
            parts = line.split(":", 1)
            potential_speaker = parts[0].strip()
            if len(potential_speaker) < 50 and not potential_speaker[0].isdigit():
                if current_speaker and current_text:
                    segments.append({
                        "speaker": current_speaker,
                        "text": " ".join(current_text),
                    })
                current_speaker = potential_speaker
                current_text = [parts[1].strip()]
                continue

        if current_speaker:
            current_text.append(line)

    if current_speaker and current_text:
        segments.append({
            "speaker": current_speaker,
            "text": " ".join(current_text),
        })

    return segments


def build_intro_narration(speakers: list[str], topics: list[str]) -> str:
    speaker_list = ", ".join(speakers[:-1]) + f" and {speakers[-1]}" if len(speakers) > 1 else speakers[0]
    topic_list = ", ".join(topics)
    return (
        f"The following debate is between {speaker_list}. "
        f"The topic of discussion is {topic_list}."
    )
