import { useState } from "react";
import { api, setToken } from "./api";

export const GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"];

export default function Login({ onDone }) {
  const [signup, setSignup] = useState(false);
  const [f, setF] = useState({ role: "donor", blood_group: "B+", sex: "M" });
  const [error, setError] = useState("");
  const bind = (key) => ({ value: f[key] || "", onChange: (e) => setF({ ...f, [key]: e.target.value }) });

  async function submit(e) {
    e.preventDefault();
    try {
      const { token } = await api(signup ? "register" : "login", f);
      setToken(token);
      onDone();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="mx-auto max-w-md p-4 pt-10">
      <h1 className="text-center text-4xl font-extrabold text-rose-700">ThalCircle</h1>
      <p className="mb-6 text-center text-slate-600">Donors arranged before the transfusion date.</p>
      <form onSubmit={submit} className="card space-y-3">
        {signup && (
          <>
            <select {...bind("role")}>
              <option value="donor">I am a donor</option>
              <option value="family">I am a patient's family</option>
            </select>
            <input placeholder="Full name" required {...bind("name")} />
            <input placeholder="Phone number" required {...bind("phone")} />
            {f.role === "donor" && (
              <>
                <div className="flex gap-2">
                  <select {...bind("blood_group")}>{GROUPS.map((g) => <option key={g}>{g}</option>)}</select>
                  <select {...bind("sex")}>
                    <option value="M">Male</option>
                    <option value="F">Female</option>
                  </select>
                </div>
                <label className="block text-sm">
                  Last donation (leave empty if never)
                  <input type="date" {...bind("last_donation")} />
                </label>
              </>
            )}
          </>
        )}
        <input placeholder="Username" required autoCapitalize="none" {...bind("username")} />
        <input placeholder="Password" type="password" required {...bind("password")} />
        {signup && (
          <label className="flex gap-2 text-sm">
            <input type="checkbox" checked={!!f.consent} onChange={(e) => setF({ ...f, consent: e.target.checked })} />
            I agree to ThalCircle storing these details to arrange blood donations.
          </label>
        )}
        {error && <p className="text-sm text-red-600">{error}</p>}
        <button className="btn w-full">{signup ? "Create account" : "Log in"}</button>
        <button type="button" className="w-full text-sm text-rose-700" onClick={() => { setSignup(!signup); setError(""); }}>
          {signup ? "I already have an account" : "New here? Register"}
        </button>
      </form>
    </div>
  );
}
