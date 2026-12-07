import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, type Day, type Routine } from "../api";
import { Path } from "../components";
import { DAYS, DAY_NAME, DAY_SHORT, daysText } from "../format";
import { useApp } from "../state";
import RemindersCard from "./RemindersCard";

function RoutineCard({ r, onChange }: { r: Routine; onChange: () => void }) {
  const [confirm, setConfirm] = useState(false);
  const [err, setErr] = useState("");

  const patch = async (changes: Parameters<typeof api.updateRoutine>[1]) => {
    setErr("");
    try {
      await api.updateRoutine(r.id, changes);
      onChange();
    } catch (e) {
      setErr((e as Error).message);
    }
  };

  const toggleDay = (d: Day) => {
    const days = r.days.includes(d) ? r.days.filter((x) => x !== d) : [...r.days, d];
    if (!days.length) return setErr("A routine needs at least one day. Pause it instead.");
    patch({ days });
  };

  return (
    <article className="routine" style={{ opacity: r.active ? 1 : 0.6 }}>
      <div className="spread">
        <input className="routine__time" type="time" value={r.departure_time.slice(0, 5)} aria-label={`Usual departure time for ${r.name}`}
          onChange={(e) => e.target.value && patch({ departure_time: e.target.value })} />
        <label className="switch" title={r.active ? "Pause" : "Resume"}>
          <input type="checkbox" checked={r.active} onChange={() => patch({ active: !r.active })} aria-label={`${r.name} active`} />
          <span />
        </label>
      </div>
      <Path from={r.origin.label} to={r.destination.label} />
      <div className="days" role="group" aria-label={`Days for ${r.name}`}>
        {DAYS.map((d) => (
          <button key={d} className="day" aria-pressed={r.days.includes(d)} aria-label={DAY_NAME[d]} onClick={() => toggleDay(d)}>
            {DAY_SHORT[d]}
          </button>
        ))}
      </div>
      <div className="spread">
        <span className="small muted">{r.active ? daysText(r.days) : "Paused"}</span>
        {confirm ? (
          <span className="row">
            <button className="link" onClick={() => setConfirm(false)}>Keep</button>
            <button className="link" style={{ color: "var(--warn)" }} onClick={async () => { await api.deleteRoutine(r.id); onChange(); }}>Delete it</button>
          </span>
        ) : (
          <button className="link" style={{ color: "var(--muted)" }} onClick={() => setConfirm(true)}>Delete</button>
        )}
      </div>
      {err && <p className="error">{err}</p>}
    </article>
  );
}

export default function Routines() {
  const { user, setUser, routines, reload } = useApp();
  const navigate = useNavigate();
  return (
    <main className="page">
      <div className="spread">
        <h1 className="h1">Routines</h1>
        <Link to="/setup" className="btn btn--small">Add</Link>
      </div>
      {routines?.length === 0 && (
        <div className="card">
          <p className="p muted">No routines yet. Add the trip you take most days.</p>
        </div>
      )}
      {routines?.map((r) => <RoutineCard key={r.id} r={r} onChange={reload} />)}

      <RemindersCard />

      <div className="push" style={{ marginTop: 24 }}>
        <p className="small muted" style={{ textAlign: "center" }}>Signed in as {user?.name}, {user?.phone}</p>
        <button className="btn btn--ghost" onClick={() => { setUser(null); navigate("/welcome"); }}>Sign out</button>
      </div>
    </main>
  );
}
