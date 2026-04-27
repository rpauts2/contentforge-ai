"use client";

import Link from "next/link";

import { useAuth } from "@/lib/auth-context";

export function AccountBadge() {
  const { user, loading, logout } = useAuth();

  if (loading) {
    return <div className="account-badge muted">…</div>;
  }

  if (!user) {
    return (
      <div className="account-badge">
        <Link href="/login" className="nav-link">
          Войти
        </Link>
        <Link href="/register" className="nav-link">
          Регистрация
        </Link>
      </div>
    );
  }

  const planLabel = user.plan === "paid" ? "PAID" : "FREE";
  return (
    <div className="account-badge">
      <div className="account-email">{user.email}</div>
      <div className={`plan-pill plan-${user.plan}`}>{planLabel}</div>
      {user.plan === "free" && (
        <Link href="/pricing" className="nav-link upgrade-link">
          Апгрейд
        </Link>
      )}
      <button type="button" className="nav-link logout-btn" onClick={() => void logout()}>
        Выйти
      </button>
    </div>
  );
}
