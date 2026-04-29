"use client";

import { useState } from "react";
import { API_URL, type PublishersMap } from "@/lib/api";
import { authHeaders } from "@/lib/auth";

type Platform =
  | "dry_run"
  | "wordpress"
  | "devto"
  | "hashnode"
  | "ghost"
  | "telegram_channel"
  | "telegraph"
  | "vk"
  | "notion"
  | "boosty"
  | "advego_store"
  | "etxt_store"
  | "textbroker"
  | "iwriter";

const ARTICLE_PLATFORMS: { id: Platform; label: string; key: keyof PublishersMap | null }[] = [
  { id: "dry_run", label: "dry_run", key: null },
  { id: "wordpress", label: "WordPress", key: "wordpress" },
  { id: "ghost", label: "Ghost", key: "ghost" },
  { id: "devto", label: "Dev.to", key: "devto" },
  { id: "hashnode", label: "Hashnode", key: "hashnode" },
  { id: "telegram_channel", label: "Telegram channel", key: "telegram_channel" },
  { id: "telegraph", label: "Telegra.ph", key: "telegraph" },
  { id: "vk", label: "VK (ВКонтакте)", key: "vk" },
  { id: "notion", label: "Notion", key: "notion" },
  { id: "boosty", label: "Boosty (browser)", key: "boosty" },
  { id: "advego_store", label: "Advego магазин (browser)", key: "advego_store" },
  { id: "etxt_store", label: "Etxt магазин (browser)", key: "etxt_store" },
  { id: "textbroker", label: "Textbroker (browser)", key: "textbroker" },
  { id: "iwriter", label: "iWriter (browser)", key: "iwriter" },
];

interface Props {
  articleId: number;
  publishers?: PublishersMap;
}

export default function PublishArticleButton({ articleId, publishers }: Props) {
  const defaultPlatform: Platform = publishers?.wordpress
    ? "wordpress"
    : publishers?.devto
    ? "devto"
    : "dry_run";
  const [platform, setPlatform] = useState<Platform>(defaultPlatform);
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
        setMsg(data.url ? `${where}: ${data.url}` : `${where} (${data.platform})`);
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
        {ARTICLE_PLATFORMS.map((p) => {
          const configured = p.key === null || (publishers?.[p.key] ?? false);
          return (
            <option key={p.id} value={p.id} disabled={!configured && p.id !== "dry_run"}>
              {p.label}
              {p.key !== null && !configured ? " (не настроен)" : ""}
            </option>
          );
        })}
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
