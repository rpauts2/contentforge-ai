"use client";

import { useState } from "react";
import { API_URL } from "@/lib/api";
import { authHeaders } from "@/lib/auth";

type Platform = "dry_run" | "etsy" | "wordpress";

interface Props {
  productId: number;
  etsyConfigured: boolean;
  wordpressConfigured: boolean;
}

export default function PublishProductButton({
  productId,
  etsyConfigured,
  wordpressConfigured,
}: Props) {
  const [platform, setPlatform] = useState<Platform>(
    etsyConfigured ? "etsy" : wordpressConfigured ? "wordpress" : "dry_run",
  );
  const [price, setPrice] = useState("5");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  async function onPublish() {
    setBusy(true);
    setMsg(null);
    try {
      const res = await fetch(`${API_URL}/products/${productId}/publish`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...authHeaders() },
        body: JSON.stringify({ platform, price_usd: parseFloat(price) || 5 }),
      });
      const data = await res.json();
      if (!res.ok) {
        setMsg(`Ошибка: ${data.detail ?? res.statusText}`);
        return;
      }
      if (data.success) {
        const where = data.needs_manual_review
          ? "черновик (ручной апрув)"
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
        <option value="etsy" disabled={!etsyConfigured}>
          etsy{etsyConfigured ? "" : " (не настроен)"}
        </option>
        <option value="wordpress" disabled={!wordpressConfigured}>
          wordpress{wordpressConfigured ? "" : " (не настроен)"}
        </option>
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
