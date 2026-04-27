import type { Metadata } from "next";
import Link from "next/link";

import { AccountBadge } from "@/components/AccountBadge";
import { AuthProvider } from "@/lib/auth-context";

import "./globals.css";

export const metadata: Metadata = {
  title: "ContentForge AI",
  description: "Двойная фабрика контента: статьи + цифровые продукты",
};

const NAV = [
  { href: "/", label: "Дашборд" },
  { href: "/articles", label: "Статьи" },
  { href: "/products", label: "Продукты" },
  { href: "/news", label: "Новости" },
  { href: "/niches", label: "Ниши" },
  { href: "/analytics", label: "Аналитика" },
  { href: "/pricing", label: "Тарифы" },
];

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ru">
      <body>
        <AuthProvider>
          <div className="layout">
            <aside className="sidebar">
              <h1 className="logo">ContentForge</h1>
              <nav>
                {NAV.map((item) => (
                  <Link key={item.href} href={item.href} className="nav-link">
                    {item.label}
                  </Link>
                ))}
              </nav>
              <div className="sidebar-footer">
                <AccountBadge />
              </div>
            </aside>
            <main className="content">{children}</main>
          </div>
        </AuthProvider>
      </body>
    </html>
  );
}
