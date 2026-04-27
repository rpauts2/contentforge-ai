const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export interface Niche {
  id: number;
  slug: string;
  name: string;
  voice: string;
  references: string;
  enabled: boolean;
}

export interface Article {
  id: number;
  niche_id: number;
  title: string;
  content: string;
  status: string;
  word_count: number;
  provider: string;
  model: string;
  created_at: string;
}

export interface Product {
  id: number;
  niche_id: number;
  type: string;
  title: string;
  description: string;
  status: string;
  created_at: string;
}

async function getJson<T>(path: string): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`API ${path} failed: ${res.status}`);
  }
  return (await res.json()) as T;
}

export const api = {
  niches: () => getJson<Niche[]>("/niches"),
  articles: (limit = 50) => getJson<Article[]>(`/articles?limit=${limit}`),
  products: (limit = 50) => getJson<Product[]>(`/products?limit=${limit}`),
  systemInfo: () =>
    getJson<{ ai_mode: string; providers_configured: { name: string; tier: string; default_model: string }[] }>(
      "/system/info",
    ),
};
