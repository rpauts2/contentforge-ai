"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { API_URL, type Niche } from "@/lib/api";
import { authHeaders } from "@/lib/auth";

const TYPES = ["pdf", "checklist", "planner", "infographic"] as const;

export default function GenerateProductForm({ niches }: { niches: Niche[] }) {
  const router = useRouter();
  const [nicheId, setNicheId] = useState<number>(niches[0]?.id ?? 0);
  const [title, setTitle] = useState("");
  const [type, setType] = useState<(typeof TYPES)[number]>("pdf");
  const [audience, setAudience] = useState("общая аудитория");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await fetch(`${API_URL}/products/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...authHeaders() },
        body: JSON.stringify({
          niche_id: nicheId,
          type,
          title,
          target_audience: audience,
        }),
      });
      if (!res.ok) {
        throw new Error(`API ${res.status}: ${await res.text()}`);
      }
      setTitle("");
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="card form">
      <h3 style={{ marginTop: 0 }}>Сгенерировать продукт</h3>
      <label>
        <span className="muted">Ниша</span>
        <select value={nicheId} onChange={(e) => setNicheId(Number(e.target.value))}>
          {niches.map((n) => (
            <option key={n.id} value={n.id}>
              {n.name}
            </option>
          ))}
        </select>
      </label>
      <label>
        <span className="muted">Тип</span>
        <select value={type} onChange={(e) => setType(e.target.value as (typeof TYPES)[number])}>
          {TYPES.map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
      </label>
      <label>
        <span className="muted">Заголовок</span>
        <input
          required
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Полный чек-лист due diligence для крипто-проектов"
        />
      </label>
      <label>
        <span className="muted">Целевая аудитория</span>
        <input value={audience} onChange={(e) => setAudience(e.target.value)} />
      </label>
      <button type="submit" disabled={busy || !title}>
        {busy ? "Генерируем..." : "Сгенерировать"}
      </button>
      {error && <div className="error">{error}</div>}
    </form>
  );
}
