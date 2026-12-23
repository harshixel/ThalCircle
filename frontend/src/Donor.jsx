import { when } from "./api";

export default function Donor({ data, act }) {
  const booked = data.invites.some((i) => i.open && (i.status === "invited" || i.status === "confirmed"));
  return (
    <div className="space-y-4">
      <div className="card">
        <p className="font-bold">Your blood group: {data.me.blood_group}</p>
        <label className="mt-2 flex gap-2 text-sm">
          <input type="checkbox" checked={data.me.available}
            onChange={(e) => act("availability", { available: e.target.checked })} />
          I agree to receive donation requests
        </label>
      </div>
      <div className="card">
        <h2 className="title">Blood donation camps</h2>
        {booked && (
          <p className="mb-2 rounded-lg bg-amber-50 p-2 text-sm text-amber-800">
            A patient is counting on you. Donating at a camp first may make you ineligible for that date.
          </p>
        )}
        {!data.camps.length && <p className="text-sm text-slate-500">No upcoming camps.</p>}
        <ul className="divide-y divide-slate-100">
          {data.camps.map((c) => (
            <li key={c.id} className="py-2">
              <p className="font-semibold">{c.title}</p>
              <p className="text-sm text-slate-600">
                {new Date(c.date).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })} · {c.place}
              </p>
            </li>
          ))}
        </ul>
      </div>
      <h2 className="title">Your requests</h2>
      {!data.invites.length && <p className="card text-slate-500">No requests yet.</p>}
      {data.invites.map((i) => {
        const canReply = i.open && (i.status === "invited" || i.status === "confirmed");
        const asking = i.status === "invited" || i.needs_reconfirm;
        return (
          <div key={i.id} className="card">
            <p className="font-bold">{when(i.due)}</p>
            <p className="text-sm">Status: {i.status.replace("_", " ")}
              {i.status === "invited" && ` · reply by ${when(i.reply_by)}`}
              {i.needs_reconfirm && ` · please reconfirm (${i.stage} h check)`}
            </p>
            {canReply && (
              <div className="mt-2 flex gap-2">
                {asking && <button className="btn" onClick={() => act(`invites/${i.id}/respond`, { answer: "yes" })}>Yes, I will come</button>}
                <button className="btn2" onClick={() => act(`invites/${i.id}/respond`, { answer: "no" })}>
                  {i.status === "invited" ? "I can't" : "Cancel my booking"}
                </button>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
