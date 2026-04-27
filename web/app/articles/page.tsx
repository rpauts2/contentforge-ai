import { api, type Article, type Niche } from "@/lib/api";
import GenerateArticleForm from "@/components/GenerateArticleForm";

export const dynamic = "force-dynamic";

export default async function ArticlesPage() {
  let articles: Article[] = [];
  let niches: Niche[] = [];
  let error: string | null = null;
  try {
    [articles, niches] = await Promise.all([api.articles(), api.niches()]);
  } catch (e) {
    error = e instanceof Error ? e.message : String(e);
  }

  return (
    <div>
      <h2>Статьи</h2>
      {error && <div className="card">Ошибка: {error}</div>}
      {!error && niches.length > 0 && <GenerateArticleForm niches={niches} />}
      {!error && articles.length === 0 && <div className="card">Статей пока нет.</div>}
      {!error && articles.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>Title</th>
              <th>Status</th>
              <th>Words</th>
              <th>Provider</th>
              <th>Created</th>
            </tr>
          </thead>
          <tbody>
            {articles.map((a) => (
              <tr key={a.id}>
                <td>{a.id}</td>
                <td>{a.title}</td>
                <td>
                  <span className="badge">{a.status}</span>
                </td>
                <td>{a.word_count}</td>
                <td>
                  {a.provider} / {a.model}
                </td>
                <td>{new Date(a.created_at).toLocaleString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
