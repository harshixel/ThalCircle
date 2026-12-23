import { useState } from "react";
import { when } from "./api";
import { GROUPS } from "./Login";

const COLORS = {
  green: ["border-l-green-500", "bg-green-100 text-green-800", "Covered"],
  amber: ["border-l-amber-500", "bg-amber-100 text-amber-800", "Waiting"],
  red: ["border-l-red-600", "bg-red-100 text-red-800", "Action needed"],
};

function Transfusion({ t, act }) {
  const confirmed = t.invites.filter((i) => i.status === "confirmed");
  const [absent, setAbsent] = useState([]);
  const [border, badge, label] = COLORS[t.coverage];
  const open = t.status === "planned";
  return (
    <div className={`card border-l-8 ${open ? border : "border-l-slate-300"}`}>
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="font-bold">{t.patient} · {t.blood_group} · {t.units} unit(s)</p>
          <p className="text-sm text-slate-600">{when(t.due)}</p>
        </div>
        <span className={`rounded-full px-3 py-1 text-xs font-bold ${open ? badge : "bg-slate-100"}`}>
          {open ? label : t.status}
        </span>
      </div>
      {open && (
        <div className={`mt-3 rounded-lg p-2 text-sm ${t.stock_ok ? "bg-green-50" : "bg-red-50"}`}>
          <p className="font-semibold">
            Blood bank stock: {t.stock_ok ? "enough units reported" : "not enough recent stock, call the bank"}
          </p>
          {t.banks.map((b) => (
            <p key={b.bank}>{b.bank}: {b.units} unit(s){b.stale && " (old figure, not counted)"}</p>
          ))}
        </div>
      )}
      <ul className="mt-3 divide-y divide-slate-100 text-sm">
        {t.invites.map((i) => (
          <li key={i.id} className="flex justify-between gap-2 py-1">
            <span>{i.donor} <span className="text-slate-400">{i.phone}</span></span>
            <span className="font-semibold">{i.needs_reconfirm ? `${i.stage} h check sent` : i.status.replace("_", " ")}</span>
          </li>
        ))}
        {!t.invites.length && <li className="py-1 text-slate-500">No eligible donor yet.</li>}
      </ul>
      {open && (
        <div className="mt-3 space-y-2">
          {confirmed.map((i) => (
            <label key={i.id} className="flex gap-2 text-sm">
              <input type="checkbox" checked={!absent.includes(i.id)}
                onChange={() => setAbsent(absent.includes(i.id) ? absent.filter((x) => x !== i.id) : [...absent, i.id])} />
              {i.donor} donated
            </label>
          ))}
          <div className="flex gap-2">
            <button className="btn2" onClick={() => act(`transfusions/${t.id}/close`, {
              action: "done", donated: confirmed.map((i) => i.id).filter((id) => !absent.includes(id)),
            })}>Mark completed</button>
            <button className="btn2" onClick={() => act(`transfusions/${t.id}/close`, { action: "cancel" })}>Cancel</button>
          </div>
        </div>
      )}
    </div>
  );
}

export default function Family({ data, act }) {
  const [p, setP] = useState({ name: "", blood_group: "B+" });
  const [t, setT] = useState({ patient: "", date: "", units: 2 });
  const patient = t.patient || data.patients[0]?.id || "";
  return (
    <div className="space-y-4">
      <form className="card space-y-2" onSubmit={(e) => { e.preventDefault(); act("transfusions", { ...t, patient }); }}>
        <h2 className="title">Transfusion calendar</h2>
        <select value={patient} onChange={(e) => setT({ ...t, patient: e.target.value })}>
          {data.patients.map((x) => <option key={x.id} value={x.id}>{x.name} ({x.blood_group})</option>)}
        </select>
        <div className="flex gap-2">
          <input type="date" required value={t.date} onChange={(e) => setT({ ...t, date: e.target.value })} />
          <input type="number" min="1" max="6" required value={t.units} aria-label="Units"
            onChange={(e) => setT({ ...t, units: e.target.value })} />
        </div>
        <button className="btn" disabled={!patient}>Book donors</button>
      </form>
      {data.transfusions.map((x) => <Transfusion key={x.id} t={x} act={act} />)}
      <details className="card">
        <summary className="cursor-pointer font-bold">Add a patient</summary>
        <form className="mt-3 flex gap-2" onSubmit={(e) => { e.preventDefault(); act("patients", p); setP({ ...p, name: "" }); }}>
          <input placeholder="Patient name" required value={p.name} onChange={(e) => setP({ ...p, name: e.target.value })} />
          <select value={p.blood_group} onChange={(e) => setP({ ...p, blood_group: e.target.value })}>
            {GROUPS.map((g) => <option key={g}>{g}</option>)}
          </select>
          <button className="btn">Add</button>
        </form>
      </details>
    </div>
  );
}
