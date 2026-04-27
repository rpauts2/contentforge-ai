import { api, type Niche } from "@/lib/api";

export const dynamic = "force-dynamic";

export default async function NichesPage() {
  let niches: Niche[] = [];
  let error: string | null = null;
  try {
    niches = await api.niches();
  } catch (e) {
    error = e instanceof Error ? e.message : String(e);
  }

  return (
    <div>
      <h2>Ниши</h2>
      {error && <div className="card">Ошибка: {error}</div>}
      {!error && niches.length === 0 && <div className="card">Ниши не загружены.</div>}
      {niches.map((n) => (
        <div className="card" key={n.id}>
          <strong>{n.name}</strong>{" "}
          <span className="badge">{n.slug}</span>
          {!n.enabled && <span className="badge">disabled</span>}
          <div className="muted" style={{ marginTop: 8 }}>
            <strong>Голос:</strong> {n.voice}
          </div>
          <div className="muted">
            <strong>Референсы:</strong> {n.references}
          </div>
        </div>
      ))}
    </div>
  );
}
