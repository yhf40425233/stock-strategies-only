"use client";
import { useEffect, useState } from "react";
import { api, errorMessage, WatchItem } from "@/lib/api";
import { EmptyState, ErrorCard, Skeleton } from "@/components/Feedback";

function industries(item: WatchItem): string {
  const list = item.industry_type?.filter(Boolean) ?? [];
  return list.length ? list.join(" / ") : "—";
}

export default function WatchlistPage() {
  const [items, setItems] = useState<WatchItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  const [stockId, setStockId] = useState("");
  const [saving, setSaving] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true); setError(null);
    api.getWatchlist(controller.signal)
      .then(data => { setItems(data.items); if (data.error) setError(data.error); })
      .catch(err => { if (!controller.signal.aborted) setError(errorMessage(err)); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [reload]);

  async function add(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const id = stockId.trim();
    if (!id || saving) return;
    setSaving(true); setError(null); setNotice(null);
    try {
      const res = await api.addWatchlist(id);
      setNotice(res.status === "exists" ? `${res.stock_id} 已在追蹤清單中` : res.status === "reenabled" ? `${res.stock_id} 已重新啟用` : `${res.stock_id} 已加入追蹤清單`);
      setStockId("");
      setReload(v => v + 1);
    } catch (err) { setError(errorMessage(err)); }
    finally { setSaving(false); }
  }

  async function remove(item: WatchItem) {
    if (busyId) return;
    setBusyId(item.stock_id); setError(null); setNotice(null);
    try {
      await api.removeWatchlist(item.stock_id);
      setItems(prev => prev.filter(x => x.stock_id !== item.stock_id));
      setNotice(`${item.stock_id} 已移除`);
    } catch (err) { setError(errorMessage(err)); }
    finally { setBusyId(null); }
  }

  return <div className="space-y-6">
    <div>
      <p className="eyebrow">WATCHLIST</p>
      <h1 className="mt-2 text-3xl font-semibold">追蹤清單</h1>
      <p className="mt-2 text-sm text-muted">watchlist 只保存股票代碼與啟用狀態；名稱、產業、市場等資訊由 taiwanstockinfo 自動帶入顯示。</p>
    </div>

    <section className="card">
      <h2 className="font-medium">新增股票</h2>
      <form onSubmit={add} className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-end">
        <div className="w-full sm:max-w-xs">
          <label htmlFor="watch-stock-id" className="label">股票代碼 *</label>
          <input id="watch-stock-id" className="input" value={stockId} onChange={e => setStockId(e.target.value)} placeholder="例如 2330" required maxLength={20} pattern="[A-Za-z0-9]{1,20}" />
        </div>
        <button type="submit" className="btn-primary sm:w-auto" disabled={saving || !stockId.trim()}>{saving ? "新增中…" : "加入清單"}</button>
      </form>
    </section>

    {notice && <p role="status" className="text-sm text-buy">{notice}</p>}
    {error && <ErrorCard message={error} retry={() => setReload(v => v + 1)} />}

    <section className="card">
      <div className="mb-4 flex items-center justify-between gap-3">
        <h2 className="font-medium">目前清單</h2>
        <span className="text-xs text-muted">{loading ? "載入中…" : `${items.length} 檔`}</span>
      </div>
      {loading ? <Skeleton rows={3} /> : !items.length ? <EmptyState title="目前沒有追蹤股票">在上方加入股票代碼後，系統會在下次選股時納入評估。</EmptyState> : <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead><tr className="border-b border-line text-left text-xs text-muted"><th className="px-3 py-2 font-medium">代碼</th><th className="px-3 py-2 font-medium">名稱</th><th className="px-3 py-2 font-medium">產業（taiwanstockinfo）</th><th className="px-3 py-2 font-medium">市場</th><th className="px-3 py-2 font-medium">資料日</th><th className="px-3 py-2 font-medium text-right">操作</th></tr></thead>
          <tbody>{items.map(item => <tr key={item.stock_id} className="border-b border-line/60">
            <td className="px-3 py-3 font-mono">{item.stock_id}</td>
            <td className="px-3 py-3">{item.name || "—"}</td>
            <td className="px-3 py-3 text-muted">{industries(item)}</td>
            <td className="px-3 py-3 text-muted">{item.market_type || "—"}</td>
            <td className="px-3 py-3 text-muted">{item.update_date || "—"}</td>
            <td className="px-3 py-3 text-right"><button className="btn-danger" disabled={busyId === item.stock_id} onClick={() => remove(item)} aria-label={`移除 ${item.stock_id}`}>{busyId === item.stock_id ? "移除中…" : "移除"}</button></td>
          </tr>)}</tbody>
        </table>
      </div>}
    </section>
  </div>;
}
