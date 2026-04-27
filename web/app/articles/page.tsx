import { api, type Article, type Niche, type SystemInfo } from "@/lib/api";
import GenerateArticleForm from "@/components/GenerateArticleForm";
import PublishArticleButton from "@/components/PublishArticleButton";

export const dynamic = "force-dynamic";

export default async function ArticlesPage() {
  let articles: Article[] = [];
  let niches: Niche[] = [];
  let info: SystemInfo | null = null;
  let error: string | null = null;
  try {
    [articles, niches, info] = await Promise.all([
      api.articles(),
      api.niches(),
      api.systemInfo(),
    ]);
  } catch (e) {
    error = e instanceof Error ? e.message : String(e);
  }
  const wpOk = info?.publishers?.wordpress ?? false;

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
              <th>Quality</th>
              <th>Provider</th>
              <th>Publish</th>
              <th>Created</th>
            </tr>
          </thead>
          <tbody>
            {articles.map((a) => (
              <tr key={a.id}>
                <td>{a.id}</td>
                <td>
                  {a.cover_url && (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={a.cover_url}
                      alt=""
                      style={{ width: 40, height: 28, objectFit: "cover", marginRight: 8, verticalAlign: "middle", borderRadius: 3 }}
                    />
                  )}
                  {a.external_url ? (
                    <a href={a.external_url} target="_blank" rel="noopener noreferrer">
                      {a.title}
                    </a>
                  ) : (
                    a.title
                  )}
                </td>
                <td>
                  <span className="badge">{a.status}</span>
                </td>
                <td>{a.word_count}</td>
                <td>
                  <QualityBadge score={a.quality_score ?? 0} />
                </td>
                <td>
                  {a.provider} / {a.model}
                </td>
                <td>
                  <PublishArticleButton
                    articleId={a.id}
                    wordpressConfigured={wpOk}
                  />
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

function QualityBadge({ score }: { score: number }) {
  if (!score) return <span className="badge">—</span>;
  const tier = score >= 80 ? "high" : score >= 60 ? "mid" : "low";
  const colour = tier === "high" ? "#3DDC97" : tier === "mid" ? "#fbbf24" : "#f87171";
  return (
    <span
      className="badge"
      style={{ background: `${colour}22`, color: colour, fontWeight: 600 }}
    >
      {score}
    </span>
  );
}
