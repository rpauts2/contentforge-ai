export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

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
  platform?: string;
  platform_post_id?: string;
  external_url?: string;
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
  files: string[];
  cover_url: string;
  status: string;
  platform?: string;
  etsy_listing_id?: string;
  external_url?: string;
  created_at: string;
}

export interface NewsRow {
  id: number;
  niche_id: number;
  title: string;
  url: string;
  source: string;
  summary: string;
  relevance_score: number;
  published_at: string | null;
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
  news: (nicheId?: number, limit = 50) =>
    getJson<NewsRow[]>(
      `/news?limit=${limit}${nicheId ? `&niche_id=${nicheId}` : ""}`,
    ),
  systemInfo: () =>
    getJson<SystemInfo>("/system/info"),
};

export interface ProviderInfo {
  name: string;
  tier?: string;
  default_model: string;
}

export interface PublishersMap {
  wordpress: boolean;
  etsy: boolean;
}

export interface BillingInfo {
  stripe_enabled: boolean;
  free_plan_quota: number;
}

export interface SystemInfo {
  ai_mode: "free" | "paid" | "auto";
  auth_required: boolean;
  providers_configured: ProviderInfo[];
  providers_free: ProviderInfo[];
  providers_paid: ProviderInfo[];
  publishers?: PublishersMap;
  billing?: BillingInfo;
}

export interface User {
  id: number;
  email: string;
  plan: "free" | "paid";
  is_admin: number;
  generations_used: number;
  stripe_subscription_id: string;
  created_at: string | null;
}

export interface AuthResponse {
  token: string;
  user: User;
}
