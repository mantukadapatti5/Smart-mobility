import { ReactNode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Link, Navigate, NavLink, Route, Routes, useLocation } from "react-router-dom";
import { api } from "./api";
import { Passenger, Staff, useLive } from "./pages";
import Driver from "./Driver";
import Alternatives from "./Alternatives";
import { Timetable } from "./Schedule";
import AiPage from "./AI";
import "leaflet/dist/leaflet.css";
import "./index.css";

type Role = "passenger" | "driver" | "admin";
type Session = { token: string; user: string; role: Role };
const DEMO_ACCOUNTS: Record<Role, { username: string; password: string; label: string }[]> = {
  admin: [{ username: "admin", password: import.meta.env.VITE_DEMO_ADMIN_PASSWORD || "", label: "Admin" }],
  driver: [
    { username: "driver1", password: import.meta.env.VITE_DEMO_DRIVER1_PASSWORD || "", label: "Driver 1" },
    { username: "driver2", password: import.meta.env.VITE_DEMO_DRIVER2_PASSWORD || "", label: "Driver 2" },
  ],
  passenger: [{ username: "passenger1", password: import.meta.env.VITE_DEMO_PASSENGER_PASSWORD || "", label: "Passenger" }],
};
const PORTALS = {
  passenger: { icon: "🧭", title: "Passenger", text: "Live buses, arrival times and alerts", grad: "from-indigo-600 to-sky-500", links: [["", "Overview"], ["live", "Live buses"], ["timetable", "Timetable"], ["ai", "AI predictions"]] },
  driver: { icon: "🚌", title: "Driver", text: "Your trip, GPS sharing and incident reports", grad: "from-emerald-600 to-teal-500", links: [["", "My trip"]] },
  admin: { icon: "🛡️", title: "Admin", text: "Control room for fleet, routes and reports", grad: "from-violet-700 to-fuchsia-500", links: [["", "Dashboard"], ["incidents", "Incidents"], ["trips", "Trips"], ["buses", "Buses"], ["routes", "Routes & stops"], ["timetable", "Timetable & platforms"], ["reports", "Reports"], ["ml", "AI / ML lab"], ["gps", "GPS monitoring"], ["stops", "Stops"], ["platforms", "Platforms"], ["users", "Users"]] },
};
const card = "rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900";
const field = "w-full rounded-xl border border-slate-300 bg-transparent p-3 outline-none focus:ring-2 focus:ring-indigo-500 dark:border-slate-700";

function Login({ role, onLogin }: { role: Role; onLogin: (s: Session) => void }) {
  const [msg, setMsg] = useState(""), [signup, setSignup] = useState(false);
  const p = PORTALS[role];
  const demos = DEMO_ACCOUNTS[role].filter((demo) => demo.password);
  return (<div className="grid min-h-screen md:grid-cols-2">
    <div className={`flex flex-col justify-center bg-gradient-to-br ${p.grad} p-10 text-white`}>
      <Link to="/" className="text-sm underline">← All portals</Link>
      <p className="mt-6 text-6xl">{p.icon}</p><h1 className="text-4xl font-black">{p.title} Portal</h1><p className="mt-2 text-lg opacity-90">{p.text}</p>
    </div>
    <div className="flex items-center justify-center p-6">
      <form className={card + " w-full max-w-sm space-y-3"} onSubmit={async (e) => {
        e.preventDefault();
        const body = { ...Object.fromEntries(new FormData(e.currentTarget)), portal: role };
        try { if (signup) await api("/api/register", "", body); onLogin(await api("/api/login", "", body)); }
        catch (x) { setMsg((x as Error).message); }
      }}>
        <h2 className="text-xl font-bold">{signup ? "Create account" : "Sign in"}</h2>
        <input name="username" placeholder="Username" required className={field} />
        <input name="password" type="password" placeholder="Password" required className={field} />
        {!signup && <div className="space-y-2">
          <p className="text-xs font-medium text-slate-500">One-click demo sign in</p>
          {demos.map((demo) => <button key={demo.username} type="button" title={`Click to fill and sign in as ${demo.label}`} onClick={(e) => {
            const form = e.currentTarget.form;
            const username = form?.querySelector<HTMLInputElement>('input[name="username"]');
            const password = form?.querySelector<HTMLInputElement>('input[name="password"]');
            if (!form || !username || !password) { setMsg("Demo login fields are unavailable."); return; }
            username.value = demo.username;
            password.value = demo.password;
            form.requestSubmit();
          }} className="w-full rounded-xl border border-dashed border-slate-300 p-3 text-sm font-medium transition hover:border-indigo-500 hover:bg-indigo-50 hover:text-indigo-700 focus:outline-none focus:ring-2 focus:ring-indigo-500 dark:border-slate-700 dark:hover:bg-slate-800 dark:hover:text-indigo-300">
            {demo.label} · {demo.username}
          </button>)}
        </div>}
        <button className={`w-full rounded-xl bg-gradient-to-r ${p.grad} p-3 font-semibold text-white`}>{signup ? "Register" : "Sign in"}</button>
        {role === "passenger" && <button type="button" className="text-sm underline" onClick={() => setSignup(!signup)}>{signup ? "I have an account" : "New passenger? Register"}</button>}
        <p className="text-sm text-red-600">{msg}</p>
      </form>
    </div>
  </div>);
}

function Profile({ session, signOut }: { session: Session; signOut: () => void }) {
  const [msg, setMsg] = useState("");
  return (<form className={card + " max-w-sm space-y-3"} onSubmit={async (e) => {
    e.preventDefault();
    try { await api("/api/password", session.token, Object.fromEntries(new FormData(e.currentTarget))); signOut(); }
    catch (x) { setMsg((x as Error).message); }
  }}>
    <h2 className="font-bold">Change password for {session.user}</h2>
    <input name="old" type="password" placeholder="Current password" required className={field} />
    <input name="new" type="password" placeholder="New password" minLength={8} required className={field} />
    <button className="rounded-xl bg-indigo-600 px-4 py-2 text-white">Save</button><p className="text-red-600">{msg}</p>
  </form>);
}

function App() {
  const { trips, online } = useLive();
  const role = useLocation().pathname.split("/")[1] as Role;
  const [session, setSession] = useState<Session | null>(() => JSON.parse(sessionStorage.getItem("session") || "null"));
  const [dark, setDark] = useState(() => localStorage.getItem("theme") === "dark");
  useEffect(() => { document.documentElement.classList.toggle("dark", dark); localStorage.setItem("theme", dark ? "dark" : "light"); }, [dark]);
  const signIn = (s: Session) => { sessionStorage.setItem("session", JSON.stringify(s)); setSession(s); };
  const signOut = () => { if (session) api("/api/logout", session.token, {}).catch(() => {}); sessionStorage.removeItem("session"); setSession(null); };

  if (!(role in PORTALS)) return (<main className="flex min-h-screen flex-col items-center justify-center gap-8 bg-slate-950 p-6 text-white">
    <div className="text-center"><p className="text-sm uppercase tracking-widest text-sky-400">Smart mobility · Mysuru pilot</p>
      <h1 className="mt-2 text-4xl font-black md:text-6xl">Smart Live Bus Tracking</h1><p className="mt-3 text-slate-400">Academic prototype with simulated data. Not official KSRTC.</p></div>
    <div className="grid w-full max-w-4xl gap-4 md:grid-cols-3">{Object.entries(PORTALS).map(([k, p]) =>
      <Link key={k} to={`/${k}`} className={`rounded-3xl bg-gradient-to-br ${p.grad} p-6 transition hover:-translate-y-1 hover:shadow-2xl`}><p className="text-4xl">{p.icon}</p><h2 className="mt-3 text-2xl font-bold">{p.title}</h2><p className="text-sm opacity-90">{p.text}</p><p className="mt-4 font-semibold">Open portal →</p></Link>)}</div>
  </main>);
  if (!session || session.role !== role) return <Login key={role} role={role} onLogin={signIn} />;

  const p = PORTALS[role];
  const page = (node: ReactNode) => <div className="space-y-4">{node}</div>;
  return (<div className="min-h-screen md:flex">
    <aside className={`bg-gradient-to-b ${p.grad} p-4 text-white md:w-60 md:shrink-0`}>
      <h1 className="text-xl font-black">{p.icon} {p.title}</h1><p className="text-xs opacity-80">{session.user} · {online ? "● live" : "○ offline, data may be old"}</p>
      <nav className="mt-4 flex flex-wrap gap-1 md:flex-col">{[...p.links, ["profile", "Profile"]].map(([to, label]) =>
        <NavLink key={to} end to={`/${role}${to && "/" + to}`} className={({ isActive }) => `rounded-xl px-3 py-2 text-sm font-medium ${isActive ? "bg-white text-slate-900" : "hover:bg-white/20"}`}>{label}</NavLink>)}
        <button onClick={() => setDark(!dark)} aria-label="Toggle theme" className="rounded-xl px-3 py-2 text-left text-sm hover:bg-white/20">{dark ? "☀ Light" : "☾ Dark"}</button>
        <button onClick={signOut} className="rounded-xl px-3 py-2 text-left text-sm hover:bg-white/20">Log out</button>
      </nav>
    </aside>
    <main className="min-w-0 flex-1 p-4 md:p-6">
      <p className="mb-4 text-xs text-slate-500">Simulated demonstration data</p>
      <Routes>
        <Route path="/passenger" element={page(<div className={card}><h2 className="text-2xl font-bold">Where is your bus?</h2><p>{trips.length} buses on trips · {trips.filter((t: any) => t.alerts.length).length} with delay alerts</p>
          {trips.flatMap((t: any) => t.alerts.map((a: any, i: number) => <p key={t.trip + "-" + i} className="mt-2 rounded-xl bg-red-100 p-3 text-red-800">⚠ {t.number}: {a.kind}, about {a.left} min wait</p>))}
          <Link to="/passenger/live" className="mt-3 inline-block rounded-xl bg-indigo-600 px-4 py-2 text-white">Track buses</Link></div>)} />
        <Route path="/passenger/live" element={page(<Passenger key="all" trips={trips} />)} />
        <Route path="/passenger/bus/:id" element={page(<><Passenger key="one" trips={trips} /><Alternatives trips={trips} /></>)} />
        <Route path="/passenger/ai" element={page(<AiPage />)} />
        <Route path="/passenger/timetable" element={page(<Timetable />)} />
        <Route path="/driver" element={page(<Driver trips={trips} session={session} />)} />
        {PORTALS.admin.links.map(([k]) => <Route key={k} path={`/admin${k && "/" + k}`} element={page(<Staff key={k} section={k || "home"} role="admin" trips={trips} session={session} />)} />)}
        <Route path={`/${role}/profile`} element={<Profile session={session} signOut={signOut} />} />
        <Route path="*" element={<Navigate to={`/${role}`} replace />} />
      </Routes>
    </main>
  </div>);
}
createRoot(document.getElementById("root")!).render(<BrowserRouter><App /></BrowserRouter>);
