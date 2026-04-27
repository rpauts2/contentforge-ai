import { api, type NewsRow } from "@/lib/api";
import ScrapeNewsButton from "@/components/ScrapeNewsButton";

export const dynamic = "force-dynamic";

export default async function NewsPage() {
  let news: NewsRow[] = [];
  let error: string | null = null;
  try {
    news = await api.news();
  } catch (e) {
    error = e instanceof Error ? e.message : String(e);
  }

  return (
    <div>
      <h2>Новости</h2>
      <ScrapeNewsButton />
      {error && <div className="card">Ошибка: {error}</div>}
      {!error && news.length === 0 && (
        <div className="card">
          Новостей пока нет. Нажми «Запустить скрапинг сейчас» — Google News RSS работает без ключа.
        </div>
      )}
      {!error && news.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>Score</th>
              <th>Title</th>
              <th>Source</th>
              <th>Published</th>
            </tr>
          </thead>
          <tbody>
            {news.map((n) => (
              <tr key={n.id}>
                <td>{n.relevance_score}</td>
                <td>
                  <a href={n.url} target="_blank" rel="noreferrer" style={{ color: "#fbbf24" }}>
                    {n.title}
                  </a>
                </td>
                <td>{n.source}</td>
                <td>{n.published_at ? new Date(n.published_at).toLocaleDateString() : "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
