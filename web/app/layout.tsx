import type { Metadata } from "next";
import Link from "next/link";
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
];

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ru">
      <body>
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
          </aside>
          <main className="content">{children}</main>
        </div>
      </body>
    </html>
  );
}
