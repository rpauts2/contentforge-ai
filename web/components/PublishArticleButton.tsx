"use client";

import { useState } from "react";
import { API_URL } from "@/lib/api";
import { authHeaders } from "@/lib/auth";

type Platform = "dry_run" | "wordpress";

interface Props {
  articleId: number;
  wordpressConfigured: boolean;
}

export default function PublishArticleButton({
  articleId,
  wordpressConfigured,
}: Props) {
  const [platform, setPlatform] = useState<Platform>(
    wordpressConfigured ? "wordpress" : "dry_run",
  );
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  async function onPublish() {
    setBusy(true);
    setMsg(null);
    try {
      const res = await fetch(`${API_URL}/articles/${articleId}/publish`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...authHeaders() },
        body: JSON.stringify({ platform }),
      });
      const data = await res.json();
      if (!res.ok) {
        setMsg(`Ошибка: ${data.detail ?? res.statusText}`);
        return;
      }
      if (data.success) {
        const where = data.needs_manual_review
          ? "как черновик (требуется ручной апрув)"
          : "опубликовано";
        setMsg(
          data.url
            ? `${where}: ${data.url}`
            : `${where} (${data.platform})`,
        );
      } else {
        setMsg(`Не удалось: ${data.error || "unknown"}`);
      }
    } catch (e) {
      setMsg(`Ошибка: ${e instanceof Error ? e.message : String(e)}`);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
      <select
        value={platform}
        onChange={(e) => setPlatform(e.target.value as Platform)}
        disabled={busy}
        style={{
          background: "#0b0f19",
          color: "#e5e7eb",
          border: "1px solid #1f2937",
          borderRadius: 6,
          padding: "4px 8px",
        }}
      >
        <option value="dry_run">dry_run</option>
        <option value="wordpress" disabled={!wordpressConfigured}>
          wordpress{wordpressConfigured ? "" : " (не настроен)"}
        </option>
      </select>
      <button
        type="button"
        onClick={onPublish}
        disabled={busy}
        style={{
          background: "#fbbf24",
          color: "#0b0f19",
          border: 0,
          borderRadius: 6,
          padding: "4px 10px",
          fontWeight: 600,
          cursor: busy ? "default" : "pointer",
        }}
      >
        {busy ? "..." : "публиковать"}
      </button>
      {msg && <span style={{ fontSize: 12, color: "#9ca3af" }}>{msg}</span>}
    </div>
  );
}
