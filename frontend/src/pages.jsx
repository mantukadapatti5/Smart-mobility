import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "./api";
import AiPage from "./AI";
import { GpsMonitor, StopsPage, Platforms } from "./Admin2";
import { MapContainer, TileLayer, CircleMarker, Polyline, Popup } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import "./index.css";
import { Timetable, ScheduleAdmin } from "./Schedule";

const card = "rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900";
const input = "w-full rounded-xl border border-slate-300 bg-white p-2.5 outline-none focus:ring-2 focus:ring-indigo-500 dark:border-slate-700 dark:bg-slate-800";
const btn = "rounded-xl bg-indigo-600 px-4 py-2 font-semibold text-white transition hover:bg-indigo-500 disabled:opacity-50";
const clock = (min) => new Date(Date.now() + min * 60000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

export function useLive() {
  const [trips, setTrips] = useState([]), [online, setOnline] = useState(false);
  useEffect(() => {
    let ws, timer, stop = false;
    const open = () => {
      ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`);
      ws.onmessage = (e) => { setTrips(JSON.parse(e.data).trips); setOnline(true); };
      ws.onclose = () => { setOnline(false); if (!stop) timer = setTimeout(open, 3000); };
    };
    open();
    return () => { stop = true; clearTimeout(timer); ws.close(); };
  }, []);
  return { trips, online };
}

export function Passenger({ trips }) {
  const [q, setQ] = useState(""), { id } = useParams();
  const list = trips.filter((t) => (!id || t.trip === +id) && [t.number, t.bus, t.route, ...t.stops.map((s) => s.name)].join(" ").toLowerCase().includes(q.toLowerCase()));
  return (<div className="space-y-4">
    <input className={input} placeholder="Search bus number, route or stop" value={q} onChange={(e) => setQ(e.target.value)} />
    <MapContainer center={[12.65, 77.1]} zoom={9} className="z-0 h-96 rounded-xl dark:[&_.leaflet-tile]:brightness-75">
      <TileLayer url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" attribution="&copy; OpenStreetMap contributors" />
      {list.map((t) => (<span key={t.trip}>
        <Polyline positions={t.stops.map((s) => [s.lat, s.lng])} />
        <CircleMarker center={[t.lat, t.lng]} radius={10} pathOptions={{ color: t.status === "Delayed" ? "red" : "green", fillOpacity: 0.9 }}>
          <Popup>{t.number} · {t.status}</Popup></CircleMarker></span>))}
    </MapContainer>
    {!list.length && <p className="animate-pulse">{trips.length ? "No buses match." : "Loading live buses…"}</p>}
    <div className="grid gap-4 md:grid-cols-2">{list.map((t) => (
      <div key={t.trip} className={card}>
        <div className="flex justify-between font-bold"><Link className="underline" to={`/passenger/bus/${t.trip}`}>{t.number} · {t.bus}</Link><span className={t.status === "Delayed" ? "text-red-600" : "text-green-700"}>{t.status}</span></div>
        <p>{t.route} · {t.operator}</p>
        {t.timing && <p className="my-1 rounded bg-slate-100 dark:bg-slate-900 p-2 text-sm"><b>{t.timing.status}</b> ({t.timing.delay} min vs schedule) · {t.timing.bus_type} · Platform: {t.timing.platform} · Board at: {t.timing.boarding}<br />
          {[["Departure", t.timing.sched_dep], ["Left", t.timing.actual_dep], ["Arrival due", t.timing.sched_arr], [t.timing.status === "Completed" ? "Arrived" : "Expected", t.timing.expected]].map(([k, v]) => `${k} ${new Date(v * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`).join(" · ")}</p>}
        {t.timing?.platform_note && <p className="rounded bg-amber-100 p-2 text-sm text-amber-900">🔔 {t.timing.platform_note}</p>}
        <p className="text-sm">Location: {t.source} ({t.lat.toFixed(4)}, {t.lng.toFixed(4)}) · updated {new Date(t.updated * 1000).toLocaleTimeString()}{t.gps_note && <b className="text-amber-600"> ⚠ {t.gps_note}</b>}{t.crowd && ` · Crowd: ${t.crowd} (reported by staff)`}</p>
        <p className="text-sm text-slate-500 dark:text-slate-400">Left start {new Date(t.started * 1000).toLocaleTimeString()} · {t.done} km done · {t.left} km left · delay {t.late} min</p>
        {t.alerts.map((a, i) => <p key={i} className="my-2 rounded bg-red-100 p-2 text-red-800 dark:bg-red-900 dark:text-red-100">⚠ {a.kind}: {a.note} — about {a.left} min more waiting</p>)}
        <div className="my-3">
          <div className="h-2 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700"><div className="h-full rounded-full bg-gradient-to-r from-indigo-500 to-emerald-400 transition-all duration-1000" style={{ width: `${(100 * t.done) / (t.done + t.left || 1)}%` }} /></div>
          <p className="mt-1 text-sm font-semibold">Next stop: {t.eta[0]?.name ?? "Arrived"}</p>
          <div className="mt-1 flex flex-wrap gap-1 text-xs">{t.stops.map((x) => <span key={x.name} className={`rounded-full px-2 py-0.5 ${x.km <= t.done ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-900 dark:text-emerald-200" : "bg-slate-100 dark:bg-slate-800"}`}>{x.km <= t.done ? "✓ " : ""}{x.name}</span>)}</div>
        </div>
        {t.stoplog.length > 0 && <details className="text-sm"><summary className="cursor-pointer">Stops passed ({t.stoplog.length})</summary>{t.stoplog.map((x) => <p key={x.stop}>{x.stop}: {new Date(x.actual * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}{x.sched && ` (scheduled ${x.sched})`}</p>)}</details>}
        <table className="mt-2 w-full text-left text-sm"><tbody>{t.eta.map((s) => (
          <tr key={s.name} className="border-t"><td className="py-1">{s.name}</td><td>{s.km} km</td><td className="font-semibold">{s.min} min</td><td>{clock(s.min)}</td><td className="text-xs text-slate-500">simple {s.naive} min</td></tr>))}</tbody></table>
        {t.status !== "Arrived" && <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">AI model: {t.model}. Times use distance, city roads, stops, rush hour and approved delays.</p>}
      </div>))}</div>
  </div>);
}

export function ReportForm({ trips, send }) {
  const submit = (e) => {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(e.target));
    send("/api/incidents", { ...f, trip_id: +f.trip_id, delay: +f.delay });
  };
  return (<form onSubmit={submit} className={card + " space-y-2"}>
    <h2 className="font-bold">Report a problem</h2>
    <select name="trip_id" className={input}>{trips.map((t) => <option key={t.trip} value={t.trip}>{t.number} · {t.route}</option>)}</select>
    <select name="kind" className={input}>{["Tyre puncture", "Breakdown", "Accident", "Traffic", "Road diversion", "Weather", "Other"].map((x) => <option key={x}>{x}</option>)}</select>
    <select name="condition" className={input}>{["Good", "Needs repair", "Out of service"].map((x) => <option key={x}>{x}</option>)}</select>
    <input name="delay" type="number" min="1" max="240" defaultValue="10" className={input} aria-label="Delay in minutes" />
    <input name="location" placeholder="Location of the problem" className={input} />
    <input name="note" placeholder="Details (shown to passengers once approved)" className={input} />
    <button className={btn} disabled={!trips.length}>Send</button>
  </form>);
}

export function DriverTools({ trip, send }) {
  const [on, setOn] = useState(false), [note, setNote] = useState("");
  useEffect(() => {
    if (!on) return;
    if (!navigator.geolocation || !window.isSecureContext) { setNote("GPS needs https or localhost. See README."); return; }
    let pos, sent = 0;
    const push = () => pos && send("/api/gps", { trip_id: trip.trip, lat: pos.latitude, lng: pos.longitude });
    const watch = navigator.geolocation.watchPosition((p) => { pos = p.coords; setNote("Sharing location. Keep this screen open."); if (Date.now() - sent > 5000) { sent = Date.now(); push(); } },
      (e) => setNote(e.message), { enableHighAccuracy: true });
    const timer = setInterval(push, 10000);
    return () => { navigator.geolocation.clearWatch(watch); clearInterval(timer); };
  }, [on, trip.trip]);
  return (<div className="mt-2 space-y-2">
    <button className={btn} onClick={() => { setOn(!on); setNote(""); }}>{on ? "Stop sharing GPS" : "Share phone GPS"}</button>
    <p className="text-sm">{note}</p>
    <div className="flex items-center gap-2 text-sm">Crowd: {["Low", "Medium", "Full"].map((level) => <button key={level} className={btn} onClick={() => send("/api/crowd", { trip_id: trip.trip, level })}>{level}</button>)}</div>
  </div>);
}

function Users({ token }) {
  const [list, setList] = useState([]), [msg, setMsg] = useState("");
  const load = () => api("/api/users", token).then(setList).catch((e) => setMsg(e.message));
  useEffect(() => { load(); }, []);
  const act = async (url, body, method) => { try { await api(url, token, body, method); setMsg("Saved ✓"); load(); } catch (e) { setMsg(e.message); } };
  return (<div className={card}><h2 className="font-bold">Users</h2>
    <form className="flex flex-wrap gap-2" onSubmit={(e) => { e.preventDefault(); act("/api/users", Object.fromEntries(new FormData(e.target))); }}>
      <input name="username" placeholder="Username" required className="rounded border p-2 dark:bg-slate-700" />
      <input name="password" type="password" placeholder="Password" required className="rounded border p-2 dark:bg-slate-700" />
      <select name="role" className="rounded border p-2 dark:bg-slate-700"><option>driver</option><option>passenger</option><option>admin</option></select>
      <button className={btn}>Create</button><span>{msg}</span>
    </form>
    {list.map((u) => <div key={u.id} className="flex items-center gap-2 border-t py-1"><span className="grow">{u.username} · {u.role} · {u.active ? "active" : "deactivated"}</span>
      <button className={btn} onClick={() => act(`/api/users/${u.id}`, { active: !u.active }, "PATCH")}>{u.active ? "Deactivate" : "Activate"}</button></div>)}
  </div>);
}

export function Staff({ role, trips, session, section }) {
  const [data, setData] = useState(null), [msg, setMsg] = useState("");
  const [bus, setBus] = useState(null), [route, setRoute] = useState(null);
  const load = () => role === "admin" && session && api("/api/admin", session.token).then(setData).catch((e) => setMsg(e.message));
  useEffect(() => { load(); const t = setInterval(load, 3000); return () => clearInterval(t); }, [session]);
  const send = async (url, body, method) => {
    try { await api(url, session.token, body, method); setMsg("Saved ✓"); load(); } catch (e) { setMsg(e.message); }
  };
  const form = (url, build) => async (e) => { e.preventDefault(); send(url, build(Object.fromEntries(new FormData(e.target)))); };
  const remove = (url) => confirm("Are you sure?") && send(url, undefined, "DELETE");
  if (role === "driver") {
    const mine = trips.filter((t) => t.driver === session.user);
    return (<div className="mx-auto max-w-lg space-y-3">
      {mine.map((t) => <div key={t.trip} className={card}>{t.number} · {t.status} · condition: {t.condition} · next: {t.eta[0]?.name ?? "destination reached"}<DriverTools trip={t} send={send} /></div>)}
      <ReportForm trips={mine} send={send} /><p>{msg}</p></div>);
  }
  if (!data) return <p>Loading… {msg}</p>;
  return (<div className="space-y-4">
    <p>{msg}</p>
    {section === "home" && <><div className="grid grid-cols-2 gap-3 md:grid-cols-4">{[["Buses", data.buses.length], ["Routes", data.routes.length], ["Stops", new Set(data.routes.flatMap((r) => JSON.parse(r.stops).map((x) => x.name))).size], ["On trip", data.trips.filter((t) => t.status === "Running").length], ["Delayed", data.trips.filter((t) => t.status === "Delayed").length], ["Arrived", data.trips.filter((t) => t.status === "Arrived").length], ["Completed trips", data.counts.completed], ["Cancelled trips", data.counts.cancelled], ["Live viewers", data.system.ws_clients], ["Database", data.system.database], ["Uptime (min)", data.system.uptime_min], ["Pending alerts", data.incidents.filter((i) => i.status === "pending").length]].map(([k, v]) => <div key={k} className={card}><p className="text-sm text-slate-500">{k}</p><p className="text-3xl font-bold">{v}</p></div>)}</div><div className={card}><h2 className="font-bold">Fleet condition</h2>{data.buses.map((b) => <p key={b.id}>{b.number} · {b.name} · {b.condition} · {b.driver || "no driver"}</p>)}
      <p className="text-sm text-slate-500 dark:text-slate-400">ML test (synthetic): MAE {data.metrics.mae}, RMSE {data.metrics.rmse}, baseline MAE {data.metrics.baseline_mae}</p></div></>}
    {section === "incidents" && <><div className={card}><h2 className="font-bold">Driver alerts and incidents</h2>
      {data.incidents.map((i) => (<div key={i.id} className="flex flex-wrap items-center gap-2 border-t py-2">
        <span className="grow">{data.trips.find((t) => t.trip === i.trip_id)?.number ?? "Trip " + i.trip_id} · {i.kind} · {i.delay} min · {i.location && i.location + " · "}{i.note} <b>[{i.status}]</b></span>
        {i.status === "pending" && ["approved", "rejected"].map((s) => <button key={s} className={btn} onClick={() => send(`/api/incidents/${i.id}`, { status: s }, "PATCH")}>{s === "approved" ? "Approve" : "Reject"}</button>)}
        {i.status === "approved" && <button className={btn} onClick={() => send(`/api/incidents/${i.id}`, { status: "resolved" }, "PATCH")}>Resolve</button>}
      </div>))}</div><ReportForm trips={data.trips} send={send} /></>}
    {section === "users" && <Users token={session.token} />}
    {section === "gps" && <><GpsMonitor trips={trips} token={session.token} /><Passenger trips={trips} /></>}
    {section === "ml" && <AiPage admin token={session.token} />}
    {section === "stops" && <StopsPage routes={data.routes} />}
    {section === "platforms" && <Platforms token={session.token} />}
    {section === "timetable" && <ScheduleAdmin token={session.token} buses={data.buses} routes={data.routes} />}
    {section === "reports" && <ScheduleAdmin reportsOnly token={session.token} buses={data.buses} routes={data.routes} />}
    {["trips", "buses", "routes"].includes(section) && <div className={card}><h2 className="font-bold">Manage</h2>
      {[["Trip", data.trips.map((t) => ({ id: t.trip, label: `${t.number} · ${t.route}` })), "trips", null],
        ["Bus", data.buses.map((b) => ({ ...b, label: b.number })), "buses", setBus],
        ["Route", data.routes.map((r) => ({ ...r, label: r.name })), "routes", setRoute]].filter(([k]) => ({ trips: "Trip", buses: "Bus", routes: "Route" })[section] === k).map(([kind, items, path, edit]) => items.map((x) => (
        <div key={kind + x.id} className="flex items-center gap-2 border-t py-1"><span className="grow">{kind}: {x.label}</span>
          {edit && <button className={btn} onClick={() => edit(x)}>Edit</button>}
          <button className={btn} onClick={() => remove(`/api/${path}/${x.id}`)}>{edit ? "Delete" : "End"}</button></div>)))}
    </div>}
    {section === "trips" && <form className={card + " space-y-2"} onSubmit={form("/api/trips", (f) => ({ bus_id: +f.bus, route_id: +f.route, speed: +f.speed }))}>
        <h2 className="font-bold">Start / restart a trip</h2>
        <select name="bus" className={input}>{data.buses.map((b) => <option key={b.id} value={b.id}>{b.number}</option>)}</select>
        <select name="route" className={input}>{data.routes.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}</select>
        <input name="speed" type="number" defaultValue="40" className={input} aria-label="Speed km/h" />
        <button className={btn}>Start</button>
      </form>}
    {section === "buses" && <form className={card + " space-y-2"} key={"bus" + bus?.id} onSubmit={async (e) => { e.preventDefault(); await send(bus ? `/api/buses/${bus.id}` : "/api/buses", Object.fromEntries(new FormData(e.target)), bus ? "PUT" : "POST"); setBus(null); }}>
        <h2 className="font-bold">{bus ? "Edit bus" : "Add bus"}</h2>
        <input name="number" placeholder="Bus number" defaultValue={bus?.number} required className={input} />
        <input name="name" placeholder="Bus name" defaultValue={bus?.name} required className={input} />
        <input name="operator" placeholder="Operator" defaultValue={bus?.operator ?? "KSRTC Demo"} className={input} />
        <select name="status" defaultValue={bus?.status ?? "Active"} className={input}><option>Active</option><option>Inactive</option></select>
        <select name="driver" defaultValue={bus?.driver} className={input}><option value="">No driver</option>{data.drivers.map((x) => <option key={x}>{x}</option>)}</select>
        <button className={btn}>{bus ? "Save" : "Add"}</button>
      </form>}
    {section === "routes" && <form className={card + " space-y-2"} key={"route" + route?.id} onSubmit={async (e) => {
        e.preventDefault();
        const f = Object.fromEntries(new FormData(e.target));
        const stops = f.stops.trim().split("\n").map((l) => { const [name, km, lat, lng, speed, dwell] = l.split(","); return { name, km: +km, lat: +lat, lng: +lng, speed: speed ? +speed : null, dwell: dwell ? +dwell : 0 }; });
        await send(route ? `/api/routes/${route.id}` : "/api/routes", { name: f.name, stops }, route ? "PUT" : "POST"); setRoute(null);
      }}>
        <h2 className="font-bold">{route ? "Edit route" : "Add route with your own distances"}</h2>
        <input name="name" placeholder="Route name" defaultValue={route?.name} required className={input} />
        <textarea name="stops" defaultValue={route && JSON.parse(route.stops).map((s) => [s.name, s.km, s.lat, s.lng, s.speed ?? "", s.dwell ?? 0].join(",")).join("\n")} rows="4" required className={input} placeholder={"One stop per line: name,km,lat,lng,speed km/h (optional),minutes stopped (optional)\nMysuru CBS,0,12.3089,76.6535\nBannur,28,12.333,76.863"} />
        <button className={btn}>{route ? "Save" : "Add route"}</button>
      </form>}
  </div>);
}

