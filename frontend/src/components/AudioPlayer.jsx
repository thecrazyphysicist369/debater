import { useState, useRef, useEffect } from "react";
import { Play, Pause, Download, Volume2 } from "lucide-react";

export default function AudioPlayer({ src, title }) {
  const audioRef = useRef(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);

  useEffect(() => {
    const audio = audioRef.current;
    if (!audio) return;

    const setDurIfReady = () => {
      const d = audio.duration;
      if (Number.isFinite(d) && d > 0) setDuration(d);
    };

    const onTime = () => setCurrentTime(audio.currentTime);
    const onMeta = () => setDurIfReady();
    const onLoadedData = () => setDurIfReady();
    const onDurationChange = () => setDurIfReady();
    const onEnd = () => setIsPlaying(false);

    audio.addEventListener("timeupdate", onTime);
    audio.addEventListener("loadedmetadata", onMeta);
    audio.addEventListener("loadeddata", onLoadedData);
    audio.addEventListener("durationchange", onDurationChange);
    audio.addEventListener("ended", onEnd);

    return () => {
      audio.removeEventListener("timeupdate", onTime);
      audio.removeEventListener("loadedmetadata", onMeta);
      audio.removeEventListener("loadeddata", onLoadedData);
      audio.removeEventListener("durationchange", onDurationChange);
      audio.removeEventListener("ended", onEnd);
    };
  }, [src]);

  const toggle = () => {
    if (!audioRef.current) return;
    if (isPlaying) {
      audioRef.current.pause();
    } else {
      audioRef.current.play();
    }
    setIsPlaying(!isPlaying);
  };

  const seek = (e) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const pct = (e.clientX - rect.left) / rect.width;
    if (audioRef.current) {
      audioRef.current.currentTime = pct * duration;
    }
  };

  const fmt = (s) => {
    if (!s || isNaN(s)) return "0:00";
    const m = Math.floor(s / 60);
    const sec = Math.floor(s % 60);
    return `${m}:${sec.toString().padStart(2, "0")}`;
  };

  const pct = duration > 0 ? (currentTime / duration) * 100 : 0;

  return (
    <div className="rounded-2xl border p-5"
      style={{ backgroundColor: "var(--color-bg-card)", borderColor: "var(--color-border)" }}>
      <audio ref={audioRef} src={src} preload="metadata" />

      {title && (
        <div className="flex items-center gap-2 mb-4">
          <Volume2 size={16} style={{ color: "var(--color-accent)" }} />
          <p className="text-sm font-medium" style={{ color: "var(--color-text-primary)" }}>
            {title}
          </p>
        </div>
      )}

      <div className="flex items-center gap-4">
        <button onClick={toggle}
          className="w-10 h-10 rounded-full flex items-center justify-center flex-shrink-0 transition-colors"
          style={{ backgroundColor: "var(--color-accent)", color: "white" }}>
          {isPlaying ? <Pause size={18} /> : <Play size={18} className="ml-0.5" />}
        </button>

        <div className="flex-1">
          <div className="h-2 rounded-full cursor-pointer overflow-hidden"
            style={{ backgroundColor: "var(--color-bg-hover)" }}
            onClick={seek}>
            <div className="h-full rounded-full transition-all"
              style={{ width: `${pct}%`, background: "linear-gradient(90deg, var(--color-accent), var(--color-purple))" }} />
          </div>
          <div className="flex justify-between mt-1.5">
            <span className="text-xs" style={{ color: "var(--color-text-muted)" }}>{fmt(currentTime)}</span>
            <span className="text-xs" style={{ color: "var(--color-text-muted)" }}>{fmt(duration)}</span>
          </div>
        </div>

        <a href={src} download className="w-9 h-9 rounded-lg flex items-center justify-center transition-colors"
          style={{ backgroundColor: "var(--color-bg-hover)", color: "var(--color-text-secondary)" }}>
          <Download size={16} />
        </a>
      </div>
    </div>
  );
}
