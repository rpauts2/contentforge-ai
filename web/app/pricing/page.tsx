"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { API_URL, type SystemInfo } from "@/lib/api";
import { authHeaders } from "@/lib/auth";
import { useAuth } from "@/lib/auth-context";

export default function PricingPage() {
  const { user, loading } = useAuth();
  const [stripeEnabled, setStripeEnabled] = useState<boolean | null>(null);
  const [quota, setQuota] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch(`${API_URL}/system/info`, { cache: "no-store" })
      .then((r) => r.json() as Promise<SystemInfo>)
      .then((info) => {
        setStripeEnabled(info.billing?.stripe_enabled ?? false);
        setQuota(info.billing?.free_plan_quota ?? 0);
      })
      .catch(() => setStripeEnabled(false));
  }, []);

  async function startCheckout() {
    setError(null);
    setBusy(true);
    try {
      const res = await fetch(`${API_URL}/billing/checkout`, {
        method: "POST",
        headers: { ...authHeaders() },
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body?.detail ?? `checkout failed (${res.status})`);
      }
      const data = (await res.json()) as { checkout_url: string };
      window.location.href = data.checkout_url;
    } catch (err) {
      setError(err instanceof Error ? err.message : "ошибка checkout");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <h2>Тарифы</h2>
      <p className="muted">
        Free — бесплатные провайдеры (Gemini / OpenRouter / Groq) с лимитом{" "}
        {quota ?? "?"} генераций. Paid — Claude / GPT-4o с фолбэком на free и без лимита.
      </p>

      <div className="pricing-grid">
        <div className="pricing-card">
          <h3>Free</h3>
          <div className="pricing-price">$0</div>
          <ul>
            <li>Бесплатные модели (Gemini, OpenRouter, Groq)</li>
            <li>До {quota ?? "—"} генераций (статья + продукт = по 1)</li>
            <li>Все ниши + новости + публикация в WP/Etsy draft</li>
          </ul>
          {user?.plan === "free" && <div className="pricing-current">Ваш текущий план</div>}
        </div>

        <div className="pricing-card pricing-card-pro">
          <h3>Paid</h3>
          <div className="pricing-price">$19/мес</div>
          <ul>
            <li>Claude 3.5 Sonnet + GPT-4o (платные)</li>
            <li>Авто-фолбэк на free при 429 / лимитах</li>
            <li>Без квоты на генерации</li>
            <li>Приоритет на новые фичи</li>
          </ul>
          {user?.plan === "paid" ? (
            <div className="pricing-current">Ваш текущий план</div>
          ) : !user ? (
            <div>
              <Link href="/login">Войдите</Link> или{" "}
              <Link href="/register">зарегистрируйтесь</Link>, чтобы апгрейдить.
            </div>
          ) : stripeEnabled === false ? (
            <div className="muted">
              Stripe не настроен в этом окружении (нужны STRIPE_SECRET_KEY и STRIPE_PRICE_ID).
            </div>
          ) : (
            <button type="button" onClick={() => void startCheckout()} disabled={busy}>
              {busy ? "Открываем Checkout…" : "Апгрейд через Stripe"}
            </button>
          )}
          {error && <div className="auth-error">{error}</div>}
        </div>
      </div>

      {!loading && user && user.plan === "free" && (
        <p className="muted">
          Использовано генераций: <strong>{user.generations_used}</strong>
          {quota ? ` из ${quota}` : ""}.
        </p>
      )}
    </div>
  );
}
