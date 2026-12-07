import { useEffect, useState } from "react";
import { api, type Booking, type Summary } from "../api";
import { providerName, rupees } from "../format";

const monthName = (ym: string) =>
  new Date(`${ym}-01T00:00:00`).toLocaleDateString("en-IN", { month: "long" });

export default function Rides() {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [rides, setRides] = useState<Booking[] | null>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    Promise.all([api.summary(), api.bookings()])
      .then(([s, b]) => {
        setSummary(s);
        setRides(b);
      })
      .catch((e) => setErr(e.message));
  }, []);

  return (
    <main className="page">
      <h1 className="h1">Rides</h1>
      {err && <p className="error">{err}</p>}

      {summary && (
        <section className="stack" style={{ gap: 14 }}>
          <div className="stack" style={{ gap: 6 }}>
            <span className="muted">Spent on autos in {monthName(summary.month)}</span>
            <span className="figure">{rupees(summary.spent)}</span>
          </div>
          <div className="stats">
            <div className="stat"><span className="tiny muted">Rides</span><b>{summary.rides}</b></div>
            <div className="stat"><span className="tiny muted">Average</span><b>{summary.average_fare ? rupees(summary.average_fare) : "–"}</b></div>
            <div className="stat"><span className="tiny muted">Saved</span><b style={{ color: "var(--auto)" }}>{rupees(summary.saved)}</b></div>
          </div>
          <p className="tiny muted">Saved is what you didn't pay compared with the next-cheapest auto at the moment you booked.</p>
        </section>
      )}

      {rides && rides.length === 0 && (
        <div className="card">
          <h2 className="h2">No rides booked yet</h2>
          <p className="p muted">Book from Today, and your spend and savings add up here.</p>
        </div>
      )}

      {rides && rides.length > 0 && (
        <section className="stack">
          <h2 className="h2">Recent</h2>
          <ul className="history">
            {rides.map((b) => {
              const when = new Date(b.created_at.endsWith("Z") || b.created_at.includes("+") ? b.created_at : `${b.created_at}Z`);
              return (
                <li key={b.id}>
                  <span className="stack" style={{ gap: 2 }}>
                    <strong>{when.toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" })}, {when.toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" })}</strong>
                    <span className="tiny muted">{providerName(b.provider)}{b.simulated ? ", practice booking" : ""}</span>
                  </span>
                  <span className="stack" style={{ gap: 2, textAlign: "right" }}>
                    <strong>{rupees(b.price)}</strong>
                    {b.alt_price && Number(b.alt_price) > Number(b.price) && (
                      <span className="tiny" style={{ color: "var(--auto)" }}>{rupees(Number(b.alt_price) - Number(b.price))} less</span>
                    )}
                  </span>
                </li>
              );
            })}
          </ul>
        </section>
      )}
    </main>
  );
}
