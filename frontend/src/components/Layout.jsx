import { NavLink } from "react-router-dom";
import { LayoutDashboard, Mic, Play, Zap } from "lucide-react";
import RuntimeLogPanel from "./RuntimeLogPanel";

const navItems = [
  { to: "/", icon: LayoutDashboard, label: "Chat Insights" },
  { to: "/voices", icon: Mic, label: "Voice Lab" },
  { to: "/generate", icon: Play, label: "Generate" },
];

export default function Layout({ children }) {
  return (
    <div className="flex h-screen overflow-hidden">
      <aside className="w-64 flex-shrink-0 flex flex-col border-r"
        style={{ backgroundColor: "var(--color-bg-secondary)", borderColor: "var(--color-border)" }}>
        <div className="p-6 flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl flex items-center justify-center"
            style={{ background: "linear-gradient(135deg, var(--color-accent), var(--color-purple))" }}>
            <Zap size={20} className="text-white" />
          </div>
          <div>
            <h1 className="text-lg font-bold" style={{ color: "var(--color-text-primary)" }}>
              The Debater
            </h1>
            <p className="text-xs" style={{ color: "var(--color-text-muted)" }}>
              Chat to Voice
            </p>
          </div>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1">
          {navItems.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-medium transition-all duration-200 ${
                  isActive ? "shadow-lg" : "hover:opacity-80"
                }`
              }
              style={({ isActive }) => ({
                backgroundColor: isActive ? "var(--color-bg-hover)" : "transparent",
                color: isActive ? "var(--color-accent)" : "var(--color-text-secondary)",
                borderLeft: isActive ? "3px solid var(--color-accent)" : "3px solid transparent",
              })}
            >
              <Icon size={18} />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="p-4 mx-3 mb-4 rounded-xl text-xs"
          style={{ backgroundColor: "var(--color-bg-card)", color: "var(--color-text-muted)" }}>
          <p className="font-medium mb-1" style={{ color: "var(--color-text-secondary)" }}>
            Powered by
          </p>
          <p>Ollama + XTTS v2 / StyleTTS2</p>
          <p>Running locally on your GPU</p>
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-h-0">
        <main className="flex-1 overflow-y-auto p-8" style={{ backgroundColor: "var(--color-bg-primary)" }}>
          {children}
        </main>
        <RuntimeLogPanel />
      </div>
    </div>
  );
}
