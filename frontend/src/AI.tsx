import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "./api";

const card = "rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900";
const field = "rounded-xl border border-slate-300 bg-transparent p-2 dark:border-slate-700";
const tip = { contentStyle: { color: "#0f172a" } };
const STEPS = [["1 · Create data", "30,000 simulated journeys. Rush hours, city roads, weather, stops and random delays decide the true travel time."],
  ["2 · Train", "Four algorithms learn from 70% of the data: linear regression, random forest, gradient boosting and histogram gradient boosting."],
  ["3 · Test", "15% chooses the best model. The last 15% stays hidden until the end. We report MAE, RMSE and R², compared with two simple estimates."],
  ["4 · Predict live", "Every 2 seconds each bus sends distance, stops left, hour, day and speed to the model. Approved incident delays are added on top."]];
const MEANING: Record<string, string> = { remaining_km: "distance to the stop", city_km: "km on city roads", stops_left: "stops on the way", dwell_total_min: "total waiting at stops",
  hour: "time of day", day_of_week: "weekday or weekend", weather: "clear, rain or heavy rain", nominal_speed: "planned speed", current_speed: "speed right now" };

export default function AiPage({ admin = false, token = "" }: { admin?: boolean; token?: string }) {
  const [info, setInfo] = useState<any>(null), [live, setLive] = useState<any>(null), [routes, setRoutes] = useState<any[]>([]), [pred, setPred] = useState<any>(null);
  const [msg, setMsg] = useState(""), [busy, setBusy] = useState(false);
  const [q, setQ] = useState({ route_id: 0, hour: 8.5, dow: 1, weather: 0, speed: 40 });
  const load = () => api("/api/ml/info").then(setInfo);
  useEffect(() => {
    load(); api("/api/routes").then((r) => { setRoutes(r); setQ((x) => ({ ...x, route_id: r[0]?.id ?? 0 })); });
    const poll = () => api("/api/ml/live").then(setLive).catch(() => {}); poll(); const timer = setInterval(poll, 5000); return () => clearInterval(timer);
  }, []);
  useEffect(() => { if (q.route_id) api(`/api/ml/predict?${new URLSearchParams(Object.entries(q).map(([k, v]) => [k, String(v)]))}`).then(setPred).catch(() => {}); }, [q]);
  if (!info) return <p className="animate-pulse">Loading the model…</p>;
  const best = info.models.find((m: any) => m.name === info.best), b = info.baselines;
  const compare = [...info.models.map((m: any) => ({ name: m.name, mae: m.mae })), { name: "Current-speed estimate", mae: b.current_speed.mae }, { name: "Timetable-speed estimate", mae: b.timetable_speed.mae }];
  const set = (k: string, v: number) => setQ({ ...q, [k]: v });
  return (<div className="space-y-4">
    <div className="rounded-3xl bg-gradient-to-br from-slate-900 via-indigo-900 to-fuchsia-800 p-6 text-white md:p-8">
      <p className="text-xs uppercase tracking-widest text-sky-300">AI arrival-time engine</p>
      <h1 className="mt-1 text-3xl font-black md:text-4xl">Every arrival time is predicted by machine learning</h1>
      <p className="mt-2 max-w-2xl text-slate-300">Best model: <b>{info.best}</b>, trained on {info.rows.toLocaleString()} synthetic journeys. The accuracy below describes the simulated world, not real KSRTC roads.</p>
      <div className="mt-5 grid grid-cols-2 gap-3 md:grid-cols-4">{[["Average error (MAE)", `${best.mae} min`], ["RMSE", `${best.rmse} min`], ["R² score", best.r2], ["Error vs speed estimate", `${Math.round(100 * (1 - best.mae / b.current_speed.mae))}% lower`]].map(([k, v]) =>
        <div key={k} className="rounded-2xl bg-white/10 p-4 backdrop-blur"><p className="text-xs text-slate-300">{k}</p><p className="text-2xl font-bold">{v}</p></div>)}</div>
    </div>
    <div className="grid gap-3 md:grid-cols-4">{STEPS.map(([t, d]) => <div key={t} className={card}><p className="font-bold text-indigo-600">{t}</p><p className="mt-1 text-sm">{d}</p></div>)}</div>

    <div className={card}><h2 className="font-bold">Algorithm comparison on unseen test data (lower error is better)</h2>
      <ResponsiveContainer width="100%" height={240}><BarChart data={compare}><CartesianGrid strokeDasharray="3 3" opacity={0.3} /><XAxis dataKey="name" fontSize={11} /><YAxis unit=" min" /><Tooltip {...tip} /><Bar dataKey="mae" name="Average error" fill="#6366f1" /></BarChart></ResponsiveContainer>
      <table className="w-full text-left text-sm"><thead><tr><th>Model</th><th>MAE</th><th>RMSE</th><th>R²</th><th>Training time</th></tr></thead>
        <tbody>{info.models.map((m: any) => <tr key={m.name} className={`border-t ${m.name === info.best ? "font-bold text-emerald-600" : ""}`}><td>{m.name}{m.name === info.best && " ✓ selected"}</td><td>{m.mae}</td><td>{m.rmse}</td><td>{m.r2}</td><td>{m.seconds}s</td></tr>)}</tbody></table>
      <p className="mt-2 text-xs text-slate-500">Split: {info.split.train} train · {info.split.validation} validation · {info.split.test} test. Selection used validation RMSE only.</p></div>

    <div className="grid gap-4 md:grid-cols-2">
      <div className={card}><h2 className="font-bold">Predicted vs actual minutes</h2><ResponsiveContainer width="100%" height={260}><ScatterChart><CartesianGrid opacity={0.3} /><XAxis type="number" dataKey="actual" name="Actual" unit=" min" /><YAxis type="number" dataKey="predicted" name="Predicted" unit=" min" /><Tooltip {...tip} /><Scatter data={info.scatter} fill="#10b981" /></ScatterChart></ResponsiveContainer><p className="text-xs">Points near the diagonal are accurate predictions.</p></div>
      <div className={card}><h2 className="font-bold">Error by time of day (min)</h2><ResponsiveContainer width="100%" height={260}><BarChart data={info.by_hour}><XAxis dataKey="hour" /><YAxis /><Tooltip {...tip} /><Legend /><Bar dataKey="ml" name="AI model" fill="#6366f1" /><Bar dataKey="current_speed" name="Current-speed estimate" fill="#f97316" /></BarChart></ResponsiveContainer><p className="text-xs">The simple estimate fails around rush hours; the model has learned them.</p></div>
      <div className={card}><h2 className="font-bold">What the model pays attention to</h2><ResponsiveContainer width="100%" height={260}><BarChart data={info.importance} layout="vertical"><XAxis type="number" /><YAxis type="category" dataKey="feature" width={110} fontSize={11} /><Tooltip {...tip} /><Bar dataKey="value" name="Error added if hidden (min)" fill="#8b5cf6" /></BarChart></ResponsiveContainer></div>
      <div className={card}><h2 className="font-bold">Live check on running buses</h2>
        {live?.stops ? <><p>Stops passed and checked: <b>{live.stops}</b></p><p>AI average error: <b className="text-emerald-600">{live.ml_mae} min</b> · simple estimate: <b className="text-orange-600">{live.naive_mae} min</b></p>
          {live.recent.map((r: any, i: number) => <p key={i} className="text-xs">Trip {r.trip} · {r.stop}: AI {r.ml_error > 0 ? "+" : ""}{r.ml_error} min, simple {r.naive_error > 0 ? "+" : ""}{r.naive_error} min</p>)}</>
          : <p>Waiting for running buses to pass stops. Each stop's first prediction is compared with the real passing time.</p>}
        <p className="mt-2 text-xs text-slate-500">Approved delay reports are not predictable, so they add error to both.</p></div>
    </div>

    <div className={card}><h2 className="font-bold">Try the predictor</h2>
      <div className="mt-2 flex flex-wrap items-end gap-3 text-sm">
        <label>Route<br /><select className={field} value={q.route_id} onChange={(e) => set("route_id", +e.target.value)}>{routes.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}</select></label>
        <label>Departure hour: {q.hour}<br /><input type="range" min={0} max={23.5} step={0.5} value={q.hour} onChange={(e) => set("hour", +e.target.value)} /></label>
        <label>Day<br /><select className={field} value={q.dow} onChange={(e) => set("dow", +e.target.value)}>{["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((d, i) => <option key={d} value={i}>{d}</option>)}</select></label>
        <label>Weather<br /><select className={field} value={q.weather} onChange={(e) => set("weather", +e.target.value)}><option value={0}>Clear</option><option value={1}>Rain</option><option value={2}>Heavy rain</option></select></label>
        <label>Planned speed<br /><input type="number" className={field + " w-24"} min={10} max={100} value={q.speed} onChange={(e) => set("speed", +e.target.value)} /></label>
      </div>
      {pred && <table className="mt-3 w-full text-left text-sm"><thead><tr><th>Stop</th><th>km</th><th>AI prediction</th><th>Simple estimate</th></tr></thead>
        <tbody>{pred.stops.map((s: any) => <tr key={s.name} className="border-t"><td>{s.name}</td><td>{s.km}</td><td className="font-bold text-indigo-600">{Math.floor(s.ml / 60)} h {Math.round(s.ml % 60)} min</td><td>{Math.round(s.naive)} min</td></tr>)}</tbody></table>}
      <p className="mt-2 text-xs text-slate-500">Features used: {info.features.map((f: string) => `${f} (${MEANING[f]})`).join(" · ")}.</p></div>

    {admin && <div className={card}><h2 className="font-bold">Admin: dataset and retraining</h2>
      <p className="text-sm">Dataset file: <code>backend/ml/artifacts/dataset.csv</code>. To use real data later, add real rows with the same columns and retrain. Last trained {info.trained}.</p>
      <div className="overflow-x-auto"><table className="my-2 w-full text-left text-xs"><thead><tr>{Object.keys(info.sample[0]).map((k) => <th key={k}>{k}</th>)}</tr></thead>
        <tbody>{info.sample.map((r: any, i: number) => <tr key={i} className="border-t">{Object.values(r).map((v: any, j) => <td key={j}>{v}</td>)}</tr>)}</tbody></table></div>
      <button disabled={busy} className="rounded-xl bg-indigo-600 px-4 py-2 font-semibold text-white disabled:opacity-50" onClick={async () => {
        setBusy(true); setMsg("Creating data and training four models, please wait about 20 seconds…");
        try { const s = await api("/api/ml/retrain?rows=30000", token, {}); setMsg(`Done. Best: ${s.model}, MAE ${s.mae} min`); load(); } catch (e) { setMsg((e as Error).message); }
        setBusy(false);
      }}>{busy ? "Training…" : "Generate new dataset and retrain"}</button><p className="mt-2 text-sm">{msg}</p></div>}
  </div>);
}
