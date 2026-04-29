"use client";

import { useState } from "react";
import { API_URL, type PublishersMap } from "@/lib/api";
import { authHeaders } from "@/lib/auth";

type Platform =
  | "dry_run"
  | "etsy"
  | "wordpress"
  | "gumroad"
  | "payhip"
  | "digiseller"
  | "telegram_channel"
  | "vk"
  | "boosty"
  | "kwork"
  | "flru"
  | "creativemarket";

const PRODUCT_PLATFORMS: { id: Platform; label: string; key: keyof PublishersMap | null }[] = [
  { id: "dry_run", label: "dry_run", key: null },
  { id: "gumroad", label: "Gumroad", key: "gumroad" },
  { id: "payhip", label: "Payhip", key: "payhip" },
  { id: "digiseller", label: "Digiseller (RU)", key: "digiseller" },
  { id: "etsy", label: "Etsy", key: "etsy" },
  { id: "wordpress", label: "WordPress", key: "wordpress" },
  { id: "telegram_channel", label: "Telegram channel", key: "telegram_channel" },
  { id: "vk", label: "VK (ВКонтакте)", key: "vk" },
  { id: "boosty", label: "Boosty (browser)", key: "boosty" },
  { id: "kwork", label: "Kwork (browser)", key: "kwork" },
  { id: "flru", label: "Fl.ru готовые работы (browser)", key: "flru" },
  { id: "creativemarket", label: "Creative Market (browser)", key: "creativemarket" },
];

interface Props {
  productId: number;
  publishers?: PublishersMap;
}

export default function PublishProductButton({ productId, publishers }: Props) {
  const defaultPlatform: Platform = publishers?.gumroad
    ? "gumroad"
    : publishers?.payhip
    ? "payhip"
    : publishers?.digiseller
    ? "digiseller"
    : publishers?.etsy
    ? "etsy"
    : publishers?.wordpress
    ? "wordpress"
    : "dry_run";
  const [platform, setPlatform] = useState<Platform>(defaultPlatform);
  const [price, setPrice] = useState("9.90");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  async function onPublish() {
    setBusy(true);
    setMsg(null);
    try {
      const res = await fetch(`${API_URL}/products/${productId}/publish`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...authHeaders() },
        body: JSON.stringify({ platform, price_usd: parseFloat(price) || 9.9 }),
      });
      const data = await res.json();
      if (!res.ok) {
        setMsg(`Ошибка: ${data.detail ?? res.statusText}`);
        return;
      }
      if (data.success) {
        const where = data.needs_manual_review ? "черновик (ручной апрув)" : "опубликовано";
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
        {PRODUCT_PLATFORMS.map((p) => {
          const configured = p.key === null || (publishers?.[p.key] ?? false);
          return (
            <option key={p.id} value={p.id} disabled={!configured && p.id !== "dry_run"}>
              {p.label}
              {p.key !== null && !configured ? " (не настроен)" : ""}
            </option>
          );
        })}
      </select>
      <input
        type="number"
        step="0.01"
        min="0"
        value={price}
        onChange={(e) => setPrice(e.target.value)}
        disabled={busy}
        style={{
          background: "#0b0f19",
          color: "#e5e7eb",
          border: "1px solid #1f2937",
          borderRadius: 6,
          padding: "4px 8px",
          width: 80,
        }}
        placeholder="$"
      />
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
