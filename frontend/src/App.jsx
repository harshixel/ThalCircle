import { useCallback, useEffect, useState } from "react";
import { api, getToken, setToken, when } from "./api";
import Login from "./Login";
import Family from "./Family";
import Donor from "./Donor";
import Bank from "./Bank";
import Map from "./Map";

export default function App() {
  const [token, setLocal] = useState(getToken());
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const logout = () => { setToken(null); setLocal(null); setData(null); };

  const load = useCallback(async () => {
    try {
      setData(await api("dashboard"));
    } catch (e) {
      if (e.status === 401) logout();
      else setError(e.message);
    }
  }, []);

  useEffect(() => {
    if (!token) return;
    load();
    const timer = setInterval(load, 10000);
    return () => clearInterval(timer);
  }, [token, load]);

  async function act(path, body) {
    setBusy(true);
    setError("");
    try {
      await api(path, body);
    } catch (e) {
      setError(e.message);
    }
    await load();
    setBusy(false);
  }

  if (!token) return <Login onDone={() => setLocal(getToken())} />;
  if (!data) return <p className="p-6">Loading… {error}</p>;
  const { me } = data;

  return (
    <div className="mx-auto max-w-6xl p-4">
      <header className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-2xl font-extrabold text-rose-700">ThalCircle</h1>
          <p className="text-sm text-slate-600">{me.name} · {me.role} · App time: {when(data.now)}</p>
        </div>
        <div className="flex gap-2">
          {me.role === "coordinator" && [1, 12, 24].map((h) => (
            <button key={h} className="btn2" disabled={busy} title="Simulate time" onClick={() => act("simulate", { hours: h })}>+{h} h</button>
          ))}
          <button className="btn2" onClick={logout}>Log out</button>
        </div>
      </header>
      {error && <p className="mb-3 rounded-lg bg-red-100 p-3 text-red-800">{error}</p>}

      <div className="grid gap-4 lg:grid-cols-2">
        <section>
          {(me.role === "family" || me.role === "coordinator") && <Family data={data} act={act} />}
          {me.role === "donor" && <Donor data={data} act={act} />}
          {me.role === "bank" && <Bank act={act} />}
        </section>
        <section className="space-y-4">
          <div className="card">
            <h2 className="title">Inbox</h2>
            <ul className="max-h-64 space-y-2 overflow-y-auto text-sm">
              {data.inbox.map((n) => (
                <li key={n.id} className="rounded-lg bg-slate-100 p-2">
                  {n.text}<span className="block text-xs text-slate-500">{when(n.created)}</span>
                </li>
              ))}
              {!data.inbox.length && <li className="text-slate-500">No messages.</li>}
            </ul>
            {me.telegram_code && (
              <p className="mt-2 text-xs text-slate-500">
                {me.telegram_linked ? "Telegram linked." : <>Telegram: send <code>/start {me.telegram_code}</code> to the bot.</>}
              </p>
            )}
          </div>
          <div className="card">
            <h2 className="title">Bank stock</h2>
            <table className="w-full text-sm">
              <tbody>
                {data.stock.map((s) => (
                  <tr key={`${s.bank_id}-${s.blood_group}`} className="border-b border-slate-100">
                    <td className="py-1">{s.bank}</td>
                    <td className="font-bold">{s.blood_group}</td>
                    <td>{s.units} u</td>
                    <td className={s.stale ? "text-amber-700" : "text-slate-500"}>
                      {s.stale && "Stale · "}{when(s.updated_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {me.role !== "donor" && data.camps.length > 0 && (
            <div className="card">
              <h2 className="title">Donation camps</h2>
              {data.camps.map((c) => <p key={c.id} className="text-sm">{c.date}: {c.title}, {c.place}</p>)}
            </div>
          )}
          <Map places={data.places} />
        </section>
      </div>
    </div>
  );
}
