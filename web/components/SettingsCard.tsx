"use client";

import { useEffect, useState } from "react";
import { API_URL, type SystemInfo } from "@/lib/api";
import { authHeaders, getAdminToken, setAdminToken } from "@/lib/auth";

const MODES = ["free", "paid", "auto"] as const;
type Mode = (typeof MODES)[number];

export default function SettingsCard({ initial }: { initial: SystemInfo }) {
  const [info, setInfo] = useState<SystemInfo>(initial);
  const [token, setToken] = useState("");
  const [savedToken, setSavedToken] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const t = getAdminToken();
    setToken(t);
    setSavedToken(t);
  }, []);

  function saveToken(e: React.FormEvent) {
    e.preventDefault();
    setAdminToken(token);
    setSavedToken(token);
  }

  async function switchMode(mode: Mode) {
    setBusy(true);
    setError(null);
    try {
      const res = await fetch(`${API_URL}/system/mode`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...authHeaders() },
        body: JSON.stringify({ mode }),
      });
      if (!res.ok) {
        throw new Error(`API ${res.status}: ${await res.text()}`);
      }
      const data: { ai_mode: Mode } = await res.json();
      setInfo({ ...info, ai_mode: data.ai_mode });
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card">
      <h3>Настройки</h3>

      <div style={{ marginBottom: 16 }}>
        <div style={{ fontWeight: 600, marginBottom: 8 }}>Режим AI</div>
        <div style={{ display: "flex", gap: 8 }}>
          {MODES.map((m) => (
            <button
              key={m}
              type="button"
              onClick={() => switchMode(m)}
              disabled={busy}
              style={{
                padding: "6px 14px",
                background: info.ai_mode === m ? "#fbbf24" : "#1f2937",
                color: info.ai_mode === m ? "#0b0f19" : "#e5e7eb",
                border: "1px solid #374151",
                borderRadius: 6,
                cursor: "pointer",
                fontWeight: info.ai_mode === m ? 700 : 400,
              }}
            >
              {m}
            </button>
          ))}
        </div>
        <div className="muted" style={{ fontSize: 12, marginTop: 6 }}>
          free — Groq/Gemini (бесплатные), paid — Claude/GPT (платные), auto — fallback по списку.
        </div>
      </div>

      <form onSubmit={saveToken} className="form" style={{ marginBottom: 8 }}>
        <label>
          Admin token{" "}
          {info.auth_required ? (
            <span className="badge" style={{ background: "#16a34a" }}>required</span>
          ) : (
            <span className="badge">optional</span>
          )}
        </label>
        <input
          type="password"
          value={token}
          onChange={(e) => setToken(e.target.value)}
          placeholder="ADMIN_API_TOKEN"
        />
        <button type="submit">
          {savedToken === token && token ? "сохранён" : "сохранить"}
        </button>
      </form>

      <div style={{ display: "flex", gap: 24, marginTop: 12, flexWrap: "wrap" }}>
        <div>
          <div style={{ fontWeight: 600, fontSize: 13 }}>Free providers</div>
          <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13 }}>
            {info.providers_free.length === 0 && <li className="muted">—</li>}
            {info.providers_free.map((p) => (
              <li key={p.name}>
                {p.name} <span className="muted">({p.default_model})</span>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <div style={{ fontWeight: 600, fontSize: 13 }}>Paid providers</div>
          <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13 }}>
            {info.providers_paid.length === 0 && <li className="muted">—</li>}
            {info.providers_paid.map((p) => (
              <li key={p.name}>
                {p.name} <span className="muted">({p.default_model})</span>
              </li>
            ))}
          </ul>
        </div>
      </div>

      {error && <div className="error">{error}</div>}
    </div>
  );
}
