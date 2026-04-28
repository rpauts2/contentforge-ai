import { api, type AnalyticsOut } from "@/lib/api";

export const dynamic = "force-dynamic";

export default async function AnalyticsPage() {
  let data: AnalyticsOut | null = null;
  let error: string | null = null;
  try {
    data = await api.analytics();
  } catch (e) {
    error = e instanceof Error ? e.message : String(e);
  }

  if (error) {
    return (
      <div>
        <h2>Аналитика</h2>
        <div className="card">Ошибка: {error}</div>
      </div>
    );
  }
  if (!data) {
    return (
      <div>
        <h2>Аналитика</h2>
        <div className="card">Загрузка…</div>
      </div>
    );
  }

  const { totals, by_niche, article_status, product_status, quality_distribution, last_30d } = data;
  const maxBucket = Math.max(...quality_distribution.map((b) => b.count), 1);
  const maxTs = Math.max(...last_30d.map((p) => p.articles + p.products), 1);

  return (
    <div>
      <h2>Аналитика</h2>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 12, marginBottom: 20 }}>
        <StatTile label="Статей всего" value={totals.articles} />
        <StatTile label="Продуктов" value={totals.products} />
        <StatTile label="Новостей в базе" value={totals.news} />
        <StatTile
          label="Средний quality-score"
          value={totals.avg_quality_score}
          accent={
            totals.avg_quality_score >= 80
              ? "#3DDC97"
              : totals.avg_quality_score >= 60
              ? "#fbbf24"
              : totals.avg_quality_score > 0
              ? "#f87171"
              : "#999"
          }
        />
      </div>

      <div className="card">
        <h3 style={{ marginTop: 0 }}>По нишам</h3>
        {by_niche.length === 0 ? (
          <div>Ниш пока нет.</div>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Ниша</th>
                <th>Статей</th>
                <th>Ø score</th>
                <th>Продуктов</th>
                <th>Новостей</th>
              </tr>
            </thead>
            <tbody>
              {by_niche.map((n) => (
                <tr key={n.niche_id}>
                  <td>{n.niche_name}</td>
                  <td>{n.articles}</td>
                  <td>
                    <QualityBadge score={n.avg_score} />
                  </td>
                  <td>{n.products}</td>
                  <td>{n.news}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12, marginTop: 20 }}>
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Распределение качества</h3>
          {quality_distribution.every((b) => b.count === 0) ? (
            <div>Нет оценённых статей.</div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
              {quality_distribution.map((b) => (
                <Bar key={b.bucket} label={b.bucket} value={b.count} max={maxBucket} />
              ))}
            </div>
          )}
        </div>
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Статусы</h3>
          <div style={{ fontSize: 13, color: "#aaa", marginBottom: 4 }}>Статьи:</div>
          <StatusList rows={article_status} />
          <div style={{ fontSize: 13, color: "#aaa", margin: "12px 0 4px" }}>Продукты:</div>
          <StatusList rows={product_status} />
        </div>
      </div>

      <div className="card" style={{ marginTop: 20 }}>
        <h3 style={{ marginTop: 0 }}>Активность за 30 дней</h3>
        {last_30d.length === 0 ? (
          <div>Нет данных за последние 30 дней.</div>
        ) : (
          <div style={{ display: "flex", gap: 4, alignItems: "flex-end", height: 120 }}>
            {last_30d.map((p) => {
              const total = p.articles + p.products;
              const h = Math.round((total / maxTs) * 100);
              return (
                <div
                  key={p.date}
                  title={`${p.date}: ${p.articles} статей, ${p.products} продуктов`}
                  style={{
                    flex: 1,
                    height: `${Math.max(h, 2)}%`,
                    background: "#fbbf24",
                    borderRadius: "2px 2px 0 0",
                    minWidth: 8,
                  }}
                />
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}

function StatTile({ label, value, accent }: { label: string; value: number; accent?: string }) {
  return (
    <div className="card" style={{ padding: "14px 16px" }}>
      <div style={{ fontSize: 12, color: "#aaa", textTransform: "uppercase", letterSpacing: 0.5 }}>{label}</div>
      <div style={{ fontSize: 28, fontWeight: 700, color: accent ?? "inherit", marginTop: 4 }}>{value}</div>
    </div>
  );
}

function QualityBadge({ score }: { score: number }) {
  if (!score) return <span className="badge">—</span>;
  const colour = score >= 80 ? "#3DDC97" : score >= 60 ? "#fbbf24" : "#f87171";
  return (
    <span
      className="badge"
      style={{ background: `${colour}22`, color: colour, fontWeight: 600 }}
    >
      {Math.round(score)}
    </span>
  );
}

function Bar({ label, value, max }: { label: string; value: number; max: number }) {
  const pct = Math.round((value / max) * 100);
  const colour =
    label === "80-100" ? "#3DDC97" : label === "60-79" ? "#fbbf24" : label === "40-59" ? "#f59e0b" : "#f87171";
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
      <div style={{ width: 60, fontSize: 13, color: "#aaa" }}>{label}</div>
      <div style={{ flex: 1, height: 18, background: "#1f1f1f", borderRadius: 3, overflow: "hidden" }}>
        <div style={{ width: `${pct}%`, height: "100%", background: colour }} />
      </div>
      <div style={{ width: 40, textAlign: "right", fontSize: 13 }}>{value}</div>
    </div>
  );
}

function StatusList({ rows }: { rows: { status: string; count: number }[] }) {
  if (rows.length === 0) return <div style={{ color: "#999" }}>нет</div>;
  return (
    <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
      {rows.map((r) => (
        <span key={r.status} className="badge">
          {r.status}: <strong>{r.count}</strong>
        </span>
      ))}
    </div>
  );
}
