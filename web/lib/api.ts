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
  slug?: string;
  content: string;
  meta_description?: string;
  keywords?: string[];
  status: string;
  platform?: string;
  platform_post_id?: string;
  external_url?: string;
  word_count: number;
  provider: string;
  model: string;
  cover_url?: string;
  quality_score?: number;
  created_at: string;
}

export interface ArticleAudit {
  article_id: number;
  score: number;
  word_count: number;
  keyword_density: number;
  has_meta_block: boolean;
  h2_count: number;
  h3_count: number;
  forbidden_hits: string[];
  issues: string[];
  meta_title?: string;
  meta_description?: string;
  meta_slug?: string;
  meta_keywords?: string[];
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
  analytics: () => getJson<AnalyticsOut>("/analytics"),
};

export interface AnalyticsOut {
  totals: {
    articles: number;
    products: number;
    news: number;
    avg_quality_score: number;
  };
  by_niche: {
    niche_id: number;
    niche_name: string;
    articles: number;
    avg_score: number;
    products: number;
    news: number;
  }[];
  article_status: { status: string; count: number }[];
  product_status: { status: string; count: number }[];
  quality_distribution: { bucket: string; count: number }[];
  last_30d: { date: string; articles: number; products: number }[];
}

export interface ProviderInfo {
  name: string;
  tier?: string;
  default_model: string;
}

export interface PublishersMap {
  wordpress: boolean;
  etsy: boolean;
  gumroad: boolean;
  payhip: boolean;
  digiseller: boolean;
  devto: boolean;
  hashnode: boolean;
  ghost: boolean;
  telegram_channel: boolean;
  telegraph: boolean;
  vk: boolean;
  notion: boolean;
  boosty: boolean;
  kwork: boolean;
  advego_store: boolean;
  etxt_store: boolean;
  textbroker: boolean;
  iwriter: boolean;
  flru: boolean;
  creativemarket: boolean;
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
