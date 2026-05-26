import { ChevronDown } from "lucide-react";

export default function ModelSelector({ label, value, onChange, options, disabled }) {
  const opts =
    options && options.length > 0
      ? options
      : [{ value: "", label: "No models loaded yet", disabled: true }];
  return (
    <div className="flex flex-col gap-1.5">
      <label className="text-xs font-medium" style={{ color: "var(--color-text-muted)" }}>
        {label}
      </label>
      <div className="relative">
        <select
          value={value}
          onChange={(e) => onChange(e.target.value)}
          disabled={disabled}
          className="w-full appearance-none rounded-xl border px-4 py-2.5 pr-10 text-sm outline-none transition-colors"
          style={{
            backgroundColor: "var(--color-bg-input)",
            borderColor: "var(--color-border)",
            color: "var(--color-text-primary)",
          }}
        >
          {opts.map((opt) => {
            const v = typeof opt === "string" ? opt : opt.value;
            const lab = typeof opt === "string" ? opt : opt.label;
            const dis = typeof opt === "object" && opt.disabled;
            return (
              <option key={lab} value={v} disabled={dis}>
                {lab}
              </option>
            );
          })}
        </select>
        <ChevronDown size={16} className="absolute right-3 top-1/2 -translate-y-1/2 pointer-events-none"
          style={{ color: "var(--color-text-muted)" }} />
      </div>
    </div>
  );
}
