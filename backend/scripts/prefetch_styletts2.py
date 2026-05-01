"""
Pre-download StyleTTS2 weights into the cached_path cache (same as first inference).
Default checkpoints are LibriTTS-trained (yl4579/StyleTTS2-LibriTTS on Hugging Face).
"""
from cached_path import cached_path

from styletts2.tts import (
    LIBRI_TTS_CHECKPOINT_URL,
    LIBRI_TTS_CONFIG_URL,
    ASR_CHECKPOINT_URL,
    ASR_CONFIG_URL,
    F0_CHECKPOINT_URL,
    BERT_CHECKPOINT_URL,
    BERT_CONFIG_URL,
    DEFAULT_TARGET_VOICE_URL,
)


def main():
    items = [
        ("LibriTTS checkpoint", LIBRI_TTS_CHECKPOINT_URL),
        ("LibriTTS config", LIBRI_TTS_CONFIG_URL),
        ("ASR checkpoint", ASR_CHECKPOINT_URL),
        ("ASR config", ASR_CONFIG_URL),
        ("F0 model", F0_CHECKPOINT_URL),
        ("PLBERT checkpoint", BERT_CHECKPOINT_URL),
        ("PLBERT config", BERT_CONFIG_URL),
        ("Default reference voice (LJSpeech sample)", DEFAULT_TARGET_VOICE_URL),
    ]
    for label, url in items:
        print(f"Downloading: {label} ...")
        path = cached_path(url)
        print(f"  -> {path}")
    print("StyleTTS2 prefetch complete.")


if __name__ == "__main__":
    main()
