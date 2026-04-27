import { api, type Product } from "@/lib/api";

export const dynamic = "force-dynamic";

export default async function ProductsPage() {
  let products: Product[] = [];
  let error: string | null = null;
  try {
    products = await api.products();
  } catch (e) {
    error = e instanceof Error ? e.message : String(e);
  }

  return (
    <div>
      <h2>Продукты</h2>
      {error && <div className="card">Ошибка: {error}</div>}
      {!error && products.length === 0 && (
        <div className="card">
          Продуктов пока нет. Сгенерируй первый через <code>POST /products/generate</code>.
        </div>
      )}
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
