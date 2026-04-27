"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { API_URL } from "@/lib/api";
import { authHeaders } from "@/lib/auth";

export default function ScrapeNewsButton({ nicheId }: { nicheId?: number }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  async function trigger() {
    setBusy(true);
    setMsg(null);
    try {
      const res = await fetch(`${API_URL}/news/scrape`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...authHeaders() },
        body: JSON.stringify({ niche_id: nicheId ?? null, keywords: [] }),
      });
      if (!res.ok) {
        throw new Error(`API ${res.status}: ${await res.text()}`);
      }
      const data = await res.json();
      setMsg(`Сохранено ${data.stored} новостей по ${data.niches} нишам`);
      router.refresh();
    } catch (err) {
      setMsg(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div style={{ marginBottom: 12 }}>
      <button onClick={trigger} disabled={busy}>
        {busy ? "Скрапим..." : "Запустить скрапинг сейчас"}
      </button>
      {msg && <span style={{ marginLeft: 12 }} className="muted">{msg}</span>}
    </div>
  );
}
