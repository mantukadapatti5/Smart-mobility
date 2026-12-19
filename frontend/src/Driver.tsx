import { useEffect, useState } from "react";
import { api } from "./api";
import { DriverTools, ReportForm } from "./pages";

const card = "rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900";
const btn = "rounded-xl bg-emerald-600 px-4 py-2 font-semibold text-white hover:bg-emerald-500";
const field = "rounded-xl border border-slate-300 bg-transparent p-2.5 dark:border-slate-700";
const hm = (ts: number) => new Date(ts * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

export default function Driver({ session, trips }: { session: any; trips: any[] }) {
  const [me, setMe] = useState<any>(null), [msg, setMsg] = useState("");
  const load = () => api("/api/driver/me", session.token).then(setMe).catch((e) => setMsg(e.message));
  useEffect(() => { load(); const timer = setInterval(load, 5000); return () => clearInterval(timer); }, []);
  const send = async (url: string, body?: object, method?: string) => {
    try { await api(url, session.token, body ?? {}, method ?? "POST"); setMsg("Saved ✓"); load(); } catch (e) { setMsg((e as Error).message); }
  };
  if (!me) return <p className="animate-pulse">Loading your assignment… {msg}</p>;
  if (!me.buses.length) return <div className={card}>No bus is assigned to your account yet. Ask the administrator.</div>;
  return (<div className="space-y-4">
    {msg && <p className="rounded-xl bg-emerald-100 p-2 text-emerald-900">{msg}</p>}
    {me.buses.map((b: any) => {
      const t = trips.find((x) => x.number === b.number), plans = me.schedules.filter((s: any) => s.bus_id === b.id);
      return (<div key={b.id} className="space-y-3">
        <div className={card}>
          <h2 className="text-xl font-bold">{b.number} · {b.name}</h2>
          <p className="text-sm">Operator: {b.operator} · Bus status: {b.status} · Vehicle condition: {b.condition}</p>
          {plans.map((s: any) => <p key={s.id} className="text-sm">Scheduled: {s.route} · departs {s.dep}, arrives {s.arr} · {s.bus_type} · Platform {s.platform} · Board at {s.boarding}
            <button className="ml-2 underline" onClick={() => send(`/api/schedules/${s.id}/start`)}>Start this scheduled trip</button></p>)}
        </div>
        {t ? (<div className={card}>
          <h3 className="font-bold">Assigned trip: {t.route} · <span className={t.status === "Delayed" ? "text-red-600" : "text-emerald-600"}>{t.status}</span></h3>
          <p className="text-sm">Started {hm(t.started)} · {t.done} km done · {t.left} km left · delay {t.late} min · next stop {t.eta[0]?.name ?? "none, destination reached"}</p>
          <div className="my-2 flex flex-wrap gap-1 text-xs">{t.stops.map((s: any) => <span key={s.name} className={`rounded-full px-2 py-0.5 ${s.km <= t.done ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 dark:bg-slate-800"}`}>{s.name}{s.dwell ? ` (${s.dwell} min stop)` : ""}</span>)}</div>
          <div className="flex gap-2">
            <button className={btn} onClick={() => send(`/api/trips/${t.trip}/status`, { status: "completed" })}>Mark completed</button>
            <button className="rounded-xl bg-red-600 px-4 py-2 font-semibold text-white" onClick={() => confirm("Cancel this trip?") && send(`/api/trips/${t.trip}/status`, { status: "cancelled" })}>Cancel trip</button>
          </div>
          <DriverTools trip={t} send={send} />
        </div>) : (<form className={card + " flex flex-wrap items-end gap-2"} onSubmit={(e) => { e.preventDefault(); const f: any = Object.fromEntries(new FormData(e.currentTarget)); send("/api/driver/start", { bus_id: b.id, route_id: +f.route, speed: +f.speed }); }}>
          <h3 className="w-full font-bold">No trip running. Start one</h3>
          <select name="route" className={field}>{me.routes.map((r: any) => <option key={r.id} value={r.id}>{r.name}</option>)}</select>
          <input name="speed" type="number" defaultValue={40} min={5} max={100} className={field} aria-label="Speed km/h" />
          <button className={btn}>Start trip</button></form>)}
        {t && <ReportForm trips={[t]} send={send} />}
      </div>);
    })}
  </div>);
}
