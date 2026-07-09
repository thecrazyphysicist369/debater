"""Quick repro for VoiceBox profile create + preview."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.voicebox_runtime import ensure_initialized
from app.services.tts_voicebox import create_mirrored_profile, synthesize_async


async def main():
    ensure_initialized()
    sample = Path(r"D:\Random Projects\the_debater\data\voices\anurag_en\sample.wav")
    if len(sys.argv) > 1:
        sample = Path(sys.argv[1])
    if not sample.is_file():
        print("Sample not found:", sample)
        return 1

    name = "vb_test_" + sample.stem
    ref = "This is a sample reference transcript for voice cloning testing."

    try:
        pid = await create_mirrored_profile(
            name=name,
            sample_wav=sample,
            reference_text=ref,
            language="en",
            default_engine="qwen",
        )
        print("created profile", pid)
    except Exception as e:
        print("create_mirrored_profile FAILED:", e)
        import traceback

        traceback.print_exc()
        return 1

    out = sample.parent / "preview_test.wav"
    meta = {
        "voicebox_profile_id": pid,
        "preview_language": "en",
        "creation_params": {"voicebox": {"default_engine": "qwen", "language": "en"}},
        "synthesis_params": {"voicebox": {"engine": "qwen", "model_size": "1.7B"}},
    }
    try:
        await synthesize_async(
            "The problem is not the policy itself.",
            pid,
            str(out),
            meta=meta,
        )
        print("synthesize ok", out, out.stat().st_size)
    except Exception as e:
        print("synthesize_async FAILED:", e)
        import traceback

        traceback.print_exc()
        return 1

    # Simulate bug: asyncio.run inside running loop
    try:
        asyncio.run(synthesize_async("test", pid, str(out), meta=meta))
        print("nested asyncio.run: unexpected success")
    except RuntimeError as e:
        print("nested asyncio.run (expected):", e)

    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
