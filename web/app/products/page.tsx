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
              <th>ID</th>
              <th>Type</th>
              <th>Title</th>
              <th>Status</th>
              <th>Created</th>
            </tr>
          </thead>
          <tbody>
            {products.map((p) => (
              <tr key={p.id}>
                <td>{p.id}</td>
                <td>{p.type}</td>
                <td>{p.title}</td>
                <td>
                  <span className="badge">{p.status}</span>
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
