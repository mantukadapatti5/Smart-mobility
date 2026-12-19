import { FormEvent, useEffect, useState } from "react";
import { api } from "./api";
import { Line, LineChart, Legend, Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

const card = "rounded-xl bg-white dark:bg-slate-800 p-4 shadow overflow-x-auto";
const input = "rounded border border-slate-300 bg-white dark:bg-slate-700 p-2";
const btn = "rounded bg-blue-700 px-3 py-2 font-semibold text-white";
const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
type Item = { id: number; number?: string; name: string };

const call = (url: string, token = "", method = "GET", body?: object) => api(url, token, body, method);

const dur = (r: any) => { const m = (s: string) => +s.slice(0, 2) * 60 + +s.slice(3); return (m(r.arr) - m(r.dep) + 1440) % 1440; };
function Table({ rows, onEdit, onStart, onDelete }: { rows: any[]; onDelete?: (r: any) => void; onEdit?: (r: any) => void; onStart?: (r: any) => void }) {
  return (<div className={card}><table className="w-full text-left text-sm">
    <thead><tr>{["Bus", "Route", "Departs", "Arrives", "AI journey time", "Days", "Type", "Platform / boarding", "Stop times", ""].map((h) => <th key={h}>{h}</th>)}</tr></thead>
    <tbody>{rows.map((r) => <tr key={r.id} className="border-t">
      <td>{r.bus}</td><td>{r.route}</td><td>{r.dep}</td><td>{r.arr}</td><td>{r.ml_min} min <span className="text-xs text-slate-500">(timetable {dur(r)})</span></td><td>{[...r.days].map((d) => DAYS[+d]).join(" ")}</td><td>{r.bus_type}</td>
      <td>{r.platform} / {r.boarding}</td><td>{r.stop_times}</td>
      <td>{!r.active && "Inactive "}{onEdit && <button className={btn} onClick={() => onEdit(r)}>Edit</button>} {onDelete && <button className={btn} onClick={() => onDelete(r)}>Delete</button>} {onStart && r.active && <button className={btn} onClick={() => onStart(r)}>Start now</button>}</td>
    </tr>)}</tbody></table>{!rows.length && <p>No schedules yet.</p>}</div>);
}

export function Timetable() {
  const [rows, setRows] = useState<any[]>([]);
  useEffect(() => { call("/api/timetable").then((r) => setRows(r.filter((x: any) => x.active))).catch(() => {}); }, []);
  return (<><p className="text-sm">Sample timetable and platform data, not official KSRTC information.</p><Table rows={rows} /></>);
}

export function ScheduleAdmin({ token, buses, routes, reportsOnly }: { reportsOnly?: boolean; token: string; buses: Item[]; routes: Item[] }) {
  const [rows, setRows] = useState<any[]>([]), [edit, setEdit] = useState<any>(null), [msg, setMsg] = useState("");
  const [days, setDays] = useState(30), [rep, setRep] = useState<any>(null);
  const load = () => Promise.all([call("/api/timetable"), call(`/api/reports?days=${days}`, token)]).then(([t, r]) => { setRows(t); setRep(r); }).catch((e) => setMsg(e.message));
  useEffect(() => { load(); const timer = setInterval(load, 5000); return () => clearInterval(timer); }, [days]);
  const act = async (p: Promise<any>) => { try { await p; setMsg("Saved ✓"); setEdit(null); load(); } catch (e) { setMsg((e as Error).message); } };
  const save = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const data = new FormData(e.currentTarget), f: any = Object.fromEntries(data);
    act(call(edit ? `/api/schedules/${edit.id}` : "/api/schedules", token, edit ? "PUT" : "POST",
      { ...f, bus_id: +f.bus_id, route_id: +f.route_id, days: data.getAll("days").join(""), active: data.has("active") }));
  };
  const field = (name: string, label: string, type = "text", value = "", required = true) =>
    <label className="text-sm">{label}<br /><input name={name} type={type} required={required} defaultValue={edit?.[name] ?? value} className={input} /></label>;
  return (<div className="space-y-4">
    {!reportsOnly && <>
    <form key={edit?.id ?? "new"} onSubmit={save} className={card + " flex flex-wrap items-end gap-2"}>
      <h2 className="w-full font-bold">{edit ? "Edit schedule" : "New schedule"}</h2>
      <select name="bus_id" className={input} defaultValue={edit?.bus_id}>{buses.map((b) => <option key={b.id} value={b.id}>{b.number}</option>)}</select>
      <select name="route_id" className={input} defaultValue={edit?.route_id}>{routes.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}</select>
      {field("dep", "Departure", "time")}{field("arr", "Arrival", "time")}{field("bus_type", "Bus type", "text", "Ordinary")}
      {field("platform", "Platform", "text", "Sample 1")}{field("boarding", "Boarding point", "text", "Sample bay")}
      {field("stop_times", "Stop times, e.g. Mandya 10:00", "text", "", false)}
      <div className="w-full text-sm">{DAYS.map((d, i) => <label key={d} className="mr-3"><input type="checkbox" name="days" value={i} defaultChecked={edit ? edit.days.includes(String(i)) : true} /> {d}</label>)}
        <label><input type="checkbox" name="active" defaultChecked={edit?.active ?? true} /> Active</label></div>
      <button className={btn}>Save schedule</button><span>{msg}</span>
    </form>
    <Table rows={rows} onDelete={(r) => confirm("Delete this schedule?") && act(call(`/api/schedules/${r.id}`, token, "DELETE"))} onEdit={setEdit} onStart={(r) => act(call(`/api/schedules/${r.id}/start`, token, "POST"))} />
    </>}
    {reportsOnly && rep && <div className={card}>
      <h2 className="font-bold">Punctuality (on time = at most 5 minutes late)</h2>
      <select className={input} value={days} onChange={(e) => setDays(+e.target.value)}><option value={1}>Last 24 hours</option><option value={7}>Last 7 days</option><option value={30}>Last 30 days</option></select>
      <p>Completed trips {rep.total.trips} · departures on time {rep.total.dep_on_time}, late {rep.total.dep_late} · arrivals on time {rep.total.arr_on_time}, late {rep.total.arr_late} · average delay {rep.total.avg_delay} min · average journey {rep.total.avg_journey} min</p>
      {!rep.total.trips ? <p>No completed scheduled trips yet.</p> : [["bus", "avg_delay", "Average delay by bus (min)"], ["route", "punctuality", "Punctuality by route (%)"], ["day", "avg_delay", "Delay trend by day (min)"]].map(([group, key, title]) =>
        <div key={title}><h3>{title}</h3><ResponsiveContainer width="100%" height={200}><BarChart data={rep[group]}><XAxis dataKey="name" /><YAxis /><Tooltip contentStyle={{ color: "#0f172a" }} /><Bar dataKey={key} fill="#3b82f6" /></BarChart></ResponsiveContainer></div>)}
      {!!rep.total.trips && [["Departure", "sched_dep", "actual_dep"], ["Arrival", "sched_arr", "actual_arr"]].map(([title, planned, actual]) => {
        const hm = (m: number) => `${String(Math.floor(m / 60) % 24).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
        return (<div key={title}><h3>Scheduled vs actual {title.toLowerCase()} (last 10 trips)</h3><ResponsiveContainer width="100%" height={220}><LineChart data={rep.recent}>
          <XAxis dataKey="name" /><YAxis domain={["auto", "auto"]} tickFormatter={hm} /><Tooltip formatter={(v: any) => hm(v)} contentStyle={{ color: "#0f172a" }} /><Legend />
          <Line dataKey={planned} name="Scheduled" stroke="#94a3b8" /><Line dataKey={actual} name="Actual" stroke="#f97316" /></LineChart></ResponsiveContainer></div>);
      })}
    </div>}
  </div>);
}
