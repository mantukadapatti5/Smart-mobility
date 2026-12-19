import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { api } from "./api";

export default function Alternatives({ trips }: { trips: any[] }) {
  const { id } = useParams();
  const sel = trips.find((t) => t.trip === Number(id));
  const [board, setBoard] = useState(""), [rows, setRows] = useState<any[]>([]);
  const stop: string = board || sel?.stops[0].name || "";
  useEffect(() => {
    if (!stop) return;
    const load = () => api(`/api/alternatives/${id}?board=${encodeURIComponent(stop)}`).then(setRows).catch(() => setRows([]));
    load(); const timer = setInterval(load, 5000); return () => clearInterval(timer);
  }, [id, stop]);
  if (!sel) return null;
  return (<div className="rounded-xl bg-white p-4 shadow dark:bg-slate-800">
    <h2 className="font-bold">Suggested alternatives to {sel.stops[sel.stops.length - 1].name}</h2>
    <label className="text-sm">Board at <select className="rounded border p-1 dark:bg-slate-700" value={stop} onChange={(e) => setBoard(e.target.value)}>
      {sel.stops.slice(0, -1).map((s: any) => <option key={s.name}>{s.name}</option>)}</select></label>
    <p className="text-sm">Suggestions only, earliest expected arrival first.</p>
    {rows.map((r, i) => <p key={i} className="border-t py-1 text-sm"><b>{r.number}</b> · {r.type} · {r.status} · wait {r.wait} min · arrives in {r.arrive} min · delay {r.delay} min · shares {r.shared} stops · {r.route}</p>)}
    {!rows.length && <p>No suitable alternative right now.</p>}
  </div>);
}
