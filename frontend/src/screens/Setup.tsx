import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, type Day, type Place, type SearchResult } from "../api";
import { PlaceSearch } from "../components";
import { DAYS, DAY_NAME, DAY_SHORT } from "../format";
import { useApp } from "../state";

type Spot = { saved?: Place; found?: SearchResult; label: string };

function SpotPicker({ title, labels, saved, value, onChange }: {
  title: string; labels: string[]; saved: Place[]; value: Spot; onChange: (s: Spot) => void;
}) {
  return (
    <section className="card">
      <h2 className="h2">{title}</h2>
      {saved.length > 0 && !value.found && (
        <div className="stack" style={{ gap: 8 }}>
          <span className="label">Your places</span>
          <div className="row" style={{ flexWrap: "wrap", gap: 8 }}>
            {saved.map((p) => (
              <button key={p.id} type="button" className="day" style={{ padding: "0 14px", width: "auto" }} aria-pressed={value.saved?.id === p.id}
                onClick={() => onChange(value.saved?.id === p.id ? { label: value.label } : { saved: p, label: p.label })}>
                {p.label}
              </button>
            ))}
          </div>
        </div>
      )}
      {!value.saved && (
        <>
          <PlaceSearch label="Search" placeholder="Area, landmark or building" value={value.found ?? null}
            onChange={(f) => onChange({ ...value, found: f ?? undefined })} />
          <div className="stack" style={{ gap: 8 }}>
            <span className="label">Call it</span>
            <div className="row" style={{ flexWrap: "wrap", gap: 8 }}>
              {labels.map((l) => (
                <button key={l} type="button" className="day" style={{ padding: "0 14px", width: "auto" }} aria-pressed={value.label === l}
                  onClick={() => onChange({ ...value, label: l })}>{l}</button>
              ))}
            </div>
          </div>
        </>
      )}
    </section>
  );
}

export default function Setup() {
  const { routines, reload } = useApp();
  const navigate = useNavigate();
  const [saved, setSaved] = useState<Place[]>([]);
  const [from, setFrom] = useState<Spot>({ label: "Home" });
  const [to, setTo] = useState<Spot>({ label: "College" });
  const [time, setTime] = useState("08:30");
  const [days, setDays] = useState<Day[]>(["mon", "tue", "wed", "thu", "fri"]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const first = routines !== null && routines.length === 0;

  useEffect(() => {
    api.places().then(setSaved).catch(() => {});
  }, []);

  const toPlace = async (s: Spot) => {
    if (s.saved) return s.saved;
    const f = s.found!;
    return api.addPlace({ label: s.label, address: `${f.name}, ${f.address}`.slice(0, 255), lat: f.lat, lng: f.lng });
  };

  const save = async () => {
    if (!(from.saved || from.found)) return setErr("Choose where you start from.");
    if (!(to.saved || to.found)) return setErr("Choose where you're going.");
    if (!days.length) return setErr("Pick at least one day.");
    setBusy(true);
    setErr("");
    try {
      const [a, b] = [await toPlace(from), await toPlace(to)];
      await api.addRoutine({ name: `${b.label} commute`, origin_place_id: a.id, destination_place_id: b.id, departure_time: time, days });
      await reload();
      navigate("/");
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="page page--bare">
      <div className="stack">
        {!first && <button className="link" style={{ justifySelf: "start" }} onClick={() => navigate(-1)}>Cancel</button>}
        <h1 className="h1">{first ? "Your daily ride" : "Add a routine"}</h1>
        <p className="p muted">Tell LeaveBy the trip you make most days. It learns the prices from there.</p>
      </div>

      <SpotPicker title="From" labels={["Home", "Hostel", "PG"]} saved={saved} value={from} onChange={setFrom} />
      <SpotPicker title="To" labels={["College", "Office", "Metro"]} saved={saved} value={to} onChange={setTo} />

      <section className="card">
        <h2 className="h2">When do you usually leave?</h2>
        <input className="input" type="time" value={time} onChange={(e) => setTime(e.target.value)} aria-label="Usual departure time" />
        <div className="days" role="group" aria-label="Days">
          {DAYS.map((d) => (
            <button key={d} type="button" className="day" aria-pressed={days.includes(d)} aria-label={DAY_NAME[d]}
              onClick={() => setDays((ds) => (ds.includes(d) ? ds.filter((x) => x !== d) : [...ds, d]))}>
              {DAY_SHORT[d]}
            </button>
          ))}
        </div>
      </section>

      <div className="push">
        {err && <p className="error">{err}</p>}
        <button className="btn" onClick={save} disabled={busy}>{busy ? "Saving" : "Save my routine"}</button>
      </div>
    </main>
  );
}
