"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { API_URL, type Niche } from "@/lib/api";
import { authHeaders } from "@/lib/auth";

export default function GenerateArticleForm({ niches }: { niches: Niche[] }) {
  const router = useRouter();
  const [nicheId, setNicheId] = useState<number>(niches[0]?.id ?? 0);
  const [topic, setTopic] = useState("");
  const [keyword, setKeyword] = useState("");
  const [words, setWords] = useState(1500);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await fetch(`${API_URL}/articles/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...authHeaders() },
        body: JSON.stringify({
          niche_id: nicheId,
          topic,
          keyword,
          target_word_count: words,
        }),
      });
      if (!res.ok) {
        throw new Error(`API ${res.status}: ${await res.text()}`);
      }
      setTopic("");
      setKeyword("");
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="card form">
      <h3 style={{ marginTop: 0 }}>Сгенерировать статью</h3>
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
        <span className="muted">Тема</span>
        <input
          required
          value={topic}
          onChange={(e) => setTopic(e.target.value)}
          placeholder="Bitcoin halving 2028: что готовить инвесторам"
        />
      </label>
      <label>
        <span className="muted">Главный ключ (SEO)</span>
        <input
          value={keyword}
          onChange={(e) => setKeyword(e.target.value)}
          placeholder="bitcoin halving"
        />
      </label>
      <label>
        <span className="muted">Целевой объём (слова)</span>
        <input
          type="number"
          min={300}
          max={4000}
          value={words}
          onChange={(e) => setWords(Number(e.target.value))}
        />
      </label>
      <button type="submit" disabled={busy || !topic}>
        {busy ? "Генерируем..." : "Сгенерировать"}
      </button>
      {error && <div className="error">{error}</div>}
    </form>
  );
}
