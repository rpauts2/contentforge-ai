import { api, type Niche, type Product } from "@/lib/api";
import GenerateProductForm from "@/components/GenerateProductForm";

export const dynamic = "force-dynamic";

export default async function ProductsPage() {
  let products: Product[] = [];
  let niches: Niche[] = [];
  let error: string | null = null;
  try {
    [products, niches] = await Promise.all([api.products(), api.niches()]);
  } catch (e) {
    error = e instanceof Error ? e.message : String(e);
  }

  return (
    <div>
      <h2>Продукты</h2>
      {error && <div className="card">Ошибка: {error}</div>}
      {!error && niches.length > 0 && <GenerateProductForm niches={niches} />}
      {!error && products.length === 0 && <div className="card">Продуктов пока нет.</div>}
      {!error && products.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>Cover</th>
              <th>Type</th>
              <th>Title</th>
              <th>Status</th>
              <th>File</th>
              <th>Created</th>
            </tr>
          </thead>
          <tbody>
            {products.map((p) => (
              <tr key={p.id}>
                <td>
                  {p.cover_url ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={p.cover_url}
                      alt=""
                      style={{ width: 64, height: 48, objectFit: "cover", borderRadius: 4 }}
                    />
                  ) : (
                    <span className="muted">—</span>
                  )}
                </td>
                <td>{p.type}</td>
                <td>{p.title}</td>
                <td>
                  <span className="badge">{p.status}</span>
                </td>
                <td>
                  {p.files?.[0] ? (
                    <a href={p.files[0]} target="_blank" rel="noreferrer" style={{ color: "#fbbf24" }}>
                      open
                    </a>
                  ) : (
                    <span className="muted">—</span>
                  )}
                </td>
                <td>{new Date(p.created_at).toLocaleString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
