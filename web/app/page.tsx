import { api } from "@/lib/api";

export const dynamic = "force-dynamic";

export default async function HomePage() {
  let providers: { name: string; tier: string; default_model: string }[] = [];
  let aiMode = "auto";
  let backendOnline = false;
  try {
    const info = await api.systemInfo();
    providers = info.providers_configured;
    aiMode = info.ai_mode;
    backendOnline = true;
  } catch {
    backendOnline = false;
  }

  return (
    <div>
      <h2>Дашборд</h2>
      <div className="card">
        <div className="muted">Backend</div>
        <strong>{backendOnline ? "online" : "offline / unreachable"}</strong>
      </div>
      <div className="card">
        <div className="muted">AI mode</div>
        <strong>{aiMode}</strong>
      </div>
      <div className="card">
        <div className="muted">Подключённые AI-провайдеры</div>
        {providers.length === 0 ? (
          <div>Не настроен ни один провайдер. Заполни .env.</div>
        ) : (
          <ul>
            {providers.map((p) => (
              <li key={p.name}>
                <strong>{p.name}</strong> <span className="badge">{p.tier}</span> — {p.default_model}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
