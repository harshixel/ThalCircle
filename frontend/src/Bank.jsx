import { useState } from "react";
import { GROUPS } from "./Login";

export default function Bank({ act }) {
  const [s, setS] = useState({ blood_group: "B+", units: 5 });
  const [c, setC] = useState({ title: "", place: "", date: "" });
  const bind = (obj, set, key) => ({ value: obj[key], onChange: (e) => set({ ...obj, [key]: e.target.value }) });
  return (
    <div className="space-y-4">
      <form className="card space-y-2" onSubmit={(e) => { e.preventDefault(); act("stock", s); }}>
        <h2 className="title">Update stock</h2>
        <div className="flex gap-2">
          <select {...bind(s, setS, "blood_group")}>{GROUPS.map((g) => <option key={g}>{g}</option>)}</select>
          <input type="number" min="0" max="999" required aria-label="Units" {...bind(s, setS, "units")} />
          <button className="btn">Save</button>
        </div>
      </form>
      <form className="card space-y-2" onSubmit={(e) => { e.preventDefault(); act("camps", c); }}>
        <h2 className="title">Announce a camp</h2>
        <input placeholder="Camp title" required {...bind(c, setC, "title")} />
        <input placeholder="Place" required {...bind(c, setC, "place")} />
        <input type="date" required {...bind(c, setC, "date")} />
        <button className="btn">Send alerts</button>
      </form>
    </div>
  );
}
