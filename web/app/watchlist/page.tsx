"use client";
import { useEffect, useState } from "react";
import { api, errorMessage, WatchItem } from "@/lib/api";
import { EmptyState, ErrorCard, Skeleton } from "@/components/Feedback";

export default function WatchlistPage() {
  const [items, setItems] = useState<WatchItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  const [stockId, setStockId] = useState("");
  const [name, setName] = useState("");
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
      const res = await api.addWatchlist(id, name.trim());
      setNotice(res.status === "exists" ? `${res.stock_id} 已在觀察清單中` : res.status === "reenabled" ? `${res.stock_id} 已重新啟用` : `${res.stock_id} 已加入觀察清單`);
      setStockId(""); setName("");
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
      <h1 className="mt-2 text-3xl font-semibold">觀察清單</h1>
      <p className="mt-2 text-sm text-muted">管理每日選股與盤前快報使用的股票清單。新增或移除後，下次執行會讀取最新資料。</p>
    </div>

    <section className="card">
      <h2 className="font-medium">新增股票</h2>
      <form onSubmit={add} className="mt-4 grid gap-3 sm:grid-cols-[180px_1fr_auto]">
        <div>
          <label htmlFor="watch-stock-id" className="label">股票代號 *</label>
          <input id="watch-stock-id" className="input" value={stockId} onChange={e => setStockId(e.target.value)} placeholder="例如 2330" required maxLength={20} pattern="[A-Za-z0-9]{1,20}" />
        </div>
        <div>
          <label htmlFor="watch-name" className="label">名稱（可選）</label>
          <input id="watch-name" className="input" value={name} onChange={e => setName(e.target.value)} placeholder="例如 台積電" maxLength={60} />
        </div>
        <div className="flex items-end">
          <button type="submit" className="btn-primary w-full sm:w-auto" disabled={saving || !stockId.trim()}>{saving ? "新增中…" : "加入清單"}</button>
        </div>
      </form>
    </section>

    {notice && <p role="status" className="text-sm text-buy">{notice}</p>}
    {error && <ErrorCard message={error} retry={() => setReload(v => v + 1)} />}

    <section className="card">
      <div className="mb-4 flex items-center justify-between gap-3">
        <h2 className="font-medium">目前清單</h2>
        <span className="text-xs text-muted">{loading ? "載入中…" : `${items.length} 檔`}</span>
      </div>
      {loading ? <Skeleton rows={3} /> : !items.length ? <EmptyState title="目前沒有觀察股票">先在上方加入股票代號，系統會在下次執行時納入評分。</EmptyState> : <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead><tr className="border-b border-line text-left text-xs text-muted"><th className="px-3 py-2 font-medium">代號</th><th className="px-3 py-2 font-medium">名稱</th><th className="px-3 py-2 font-medium">分類</th><th className="px-3 py-2 font-medium text-right">操作</th></tr></thead>
          <tbody>{items.map(item => <tr key={item.stock_id} className="border-b border-line/60">
            <td className="px-3 py-3 font-mono">{item.stock_id}</td>
            <td className="px-3 py-3">{item.name || "—"}</td>
            <td className="px-3 py-3 text-muted">{item.category || "—"}</td>
            <td className="px-3 py-3 text-right"><button className="btn-danger" disabled={busyId === item.stock_id} onClick={() => remove(item)} aria-label={`移除 ${item.stock_id}`}>{busyId === item.stock_id ? "移除中…" : "移除"}</button></td>
          </tr>)}</tbody>
        </table>
      </div>}
    </section>
  </div>;
}
