import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, type CheckIn as CheckInT } from "../api";
import { Path } from "../components";
import { clock, clockText, todayIST } from "../format";

function Plan({ c, onChange }: { c: CheckInT; onChange: (c: CheckInT) => void }) {
  const [time, setTime] = useState(c.departure_time.slice(0, 5));
  const [err, setErr] = useState("");
  const usual = c.routine.departure_time.slice(0, 5);

  const answer = async (status: "going" | "skipped") => {
    setErr("");
    try {
      onChange(await api.answerCheckin(c.routine.id, c.day, { status, departure_time: status === "going" && time !== usual ? time : null }));
    } catch (e) {
      setErr((e as Error).message);
    }
  };

  const t = clock(c.departure_time);
  return (
    <article className="routine">
      <div className="spread">
        <Path from={c.routine.origin.label} to={c.routine.destination.label} />
        <span className={`small ${c.status === "skipped" ? "muted" : ""}`} style={c.status === "going" ? { color: "var(--auto)", fontWeight: 650 } : undefined}>
          {c.status === "going" ? "Going" : c.status === "skipped" ? "Skipped" : "Not answered"}
        </span>
      </div>
      {c.status !== "skipped" && (
        <p className="p" style={{ fontSize: 15 }}>
          Leaving at <strong>{t.clock} {t.period}</strong>{c.is_override ? " (changed for this day)" : ""}.
          {c.planned_leave_by && c.planned_leave_by !== c.departure_time && <> We'll suggest leaving by {clockText(c.planned_leave_by)} if it's cheaper.</>}
        </p>
      )}
      <label className="spread">
        <span className="small muted">Leave at</span>
        <input className="input" type="time" style={{ width: 130, height: 44, fontSize: 16 }} value={time} onChange={(e) => setTime(e.target.value)} aria-label="Departure time for this day" />
      </label>
      <div className="row">
        <button className="btn btn--small" style={{ flex: 1 }} onClick={() => answer("going")}>{c.status === "going" ? "Update" : "I'm going"}</button>
        <button className="btn btn--small btn--ghost" style={{ flex: 1 }} onClick={() => answer("skipped")} disabled={c.status === "skipped"}>Skip this day</button>
      </div>
      {err && <p className="error">{err}</p>}
    </article>
  );
}

export default function CheckIn() {
  const [params] = useSearchParams();
  const day = params.get("day") ?? todayIST(1).iso;
  const [items, setItems] = useState<CheckInT[] | null>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    api.checkins(day).then(setItems).catch((e) => setErr(e.message));
  }, [day]);

  const label = day === todayIST(0).iso ? "Today" : day === todayIST(1).iso ? "Tomorrow" :
    new Date(`${day}T00:00:00`).toLocaleDateString("en-IN", { weekday: "long", day: "numeric", month: "short" });

  return (
    <main className="page">
      <div className="stack" style={{ gap: 6 }}>
        <Link className="link" to="/" style={{ justifySelf: "start" }}>Back to Today</Link>
        <h1 className="h1">{label}</h1>
        <p className="p muted">Going as usual, leaving at a different time, or taking the day off? Your morning alert follows what you choose here.</p>
      </div>
      {err && <p className="error">{err}</p>}
      {items?.length === 0 && <div className="card"><p className="p muted">None of your routines run on this day.</p></div>}
      {items?.map((c) => (
        <Plan key={c.routine.id} c={c} onChange={(n) => setItems((all) => all!.map((x) => (x.routine.id === n.routine.id ? n : x)))} />
      ))}
    </main>
  );
}
