import { useEffect, useState } from "react";
import { api } from "./api";

const card = "overflow-x-auto rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900";
const btn = "rounded-xl bg-indigo-600 px-3 py-1.5 font-semibold text-white";
const field = "rounded-xl border border-slate-300 bg-transparent p-2 dark:border-slate-700";

export function GpsMonitor({ trips, token }: { trips: any[]; token: string }) {
  const [hist, setHist] = useState<any[] | null>(null);
  return (<div className={card}><h2 className="font-bold">GPS monitoring</h2>
    <table className="w-full text-left text-sm"><thead><tr><th>Bus</th><th>Latitude</th><th>Longitude</th><th>Source</th><th>Last update</th><th>Notes</th><th /></tr></thead>
      <tbody>{trips.map((t) => { const age = Math.round(Date.now() / 1000 - t.updated); return (<tr key={t.trip} className="border-t">
        <td>{t.number}</td><td>{t.lat.toFixed(5)}</td><td>{t.lng.toFixed(5)}</td><td>{t.source}</td><td>{age} s ago</td>
        <td className="text-amber-600">{t.gps_note || (age > 30 ? "Stale position" : "")}</td>
        <td><button className={btn} onClick={() => api(`/api/gps/${t.trip}/history`, token).then(setHist)}>History</button></td></tr>); })}</tbody></table>
    {!trips.length && <p>No trips are running.</p>}
    {hist && <><h3 className="mt-3 font-semibold">Latest recorded positions</h3>{hist.map((h) => <p key={h.id} className="text-sm">{new Date(h.at * 1000).toLocaleTimeString()} · {h.lat.toFixed(5)}, {h.lng.toFixed(5)} · {h.source}</p>)}{!hist.length && <p>No history yet.</p>}</>}
  </div>);
}

export function StopsPage({ routes }: { routes: any[] }) {
  return (<div className={card}><h2 className="font-bold">Stops by route (edit them on the Routes page)</h2>
    <table className="w-full text-left text-sm"><thead><tr><th>Route</th><th>#</th><th>Stop</th><th>km from start</th><th>Latitude, longitude</th><th>Speed to here</th><th>Stop time</th></tr></thead>
      <tbody>{routes.flatMap((r) => JSON.parse(r.stops).map((s: any, i: number, all: any[]) => <tr key={r.id + s.name} className="border-t">
        <td>{r.name}</td><td>{i + 1}</td><td>{s.name}</td><td>{s.km}{i ? ` (+${(s.km - all[i - 1].km).toFixed(1)})` : ""}</td><td>{s.lat}, {s.lng}</td><td>{s.speed ? s.speed + " km/h" : "bus default"}</td><td>{s.dwell || 0} min</td></tr>))}</tbody></table>
  </div>);
}

export function Platforms({ token }: { token: string }) {
  const [rows, setRows] = useState<any[]>([]), [msg, setMsg] = useState("");
  const load = () => api("/api/timetable").then(setRows);
  useEffect(() => { load(); }, []);
  const save = async (e: any, r: any) => {
    e.preventDefault();
    const f: any = Object.fromEntries(new FormData(e.currentTarget));
    const { id, bus, route, platform_prev, platform_changed, ...plan } = r;
    try { await api(`/api/schedules/${id}`, token, { ...plan, ...f }, "PUT"); setMsg("Saved ✓ passengers will see the platform change"); load(); } catch (x) { setMsg((x as Error).message); }
  };
  return (<div className={card}><h2 className="font-bold">Platforms and boarding points (sample values unless verified)</h2><p>{msg}</p>
    {rows.map((r) => <form key={r.id + r.platform + r.boarding} onSubmit={(e) => save(e, r)} className="flex flex-wrap items-center gap-2 border-t py-2 text-sm">
      <span className="w-64">{r.bus} · {r.route} · {r.dep}</span>
      <input name="platform" defaultValue={r.platform} className={field} aria-label="Platform" /><input name="boarding" defaultValue={r.boarding} className={field} aria-label="Boarding point" />
      <button className={btn}>Save</button></form>)}
    {!rows.length && <p>Create a schedule first.</p>}
  </div>);
}
