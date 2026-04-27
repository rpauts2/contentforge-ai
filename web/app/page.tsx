import { api, type SystemInfo } from "@/lib/api";
import SettingsCard from "@/components/SettingsCard";

export const dynamic = "force-dynamic";

export default async function HomePage() {
  let info: SystemInfo | null = null;
  let backendOnline = false;
  try {
    info = await api.systemInfo();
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
      {info ? (
        <SettingsCard initial={info} />
      ) : (
        <div className="card">Backend недоступен — настройки скрыты.</div>
      )}
    </div>
  );
}
