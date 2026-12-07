import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api, type Booking, type Forecast, type Quote, type Routine } from "../api";
import { AutoIcon, BikeIcon, Seg } from "../components";
import { clock, clockText, greeting, minutesOf, nextRide, providerName, PROVIDERS, rupees, vehicleName } from "../format";
import { useApp } from "../state";

function Meter({ routine, f, when }: { routine: Routine; f: Forecast | null; when: string }) {
  const leave = f ? clock(f.leave_by) : null;
  const usual = clock(routine.departure_time);
  const saving = f ? Math.round(Number(f.saving)) : 0;
  const late = f ? Math.round(Number(f.late_price) - Number(f.usual_price)) : 0;
  const fromHistory = f?.slots.filter((s) => s.source === "history").length ?? 0;

  return (
    <section className={`meter ${f ? "" : "meter--loading"}`} aria-live="polite">
      <div className="meter__top">
        <span className="meter__brand">LeaveBy</span>
        <span>{when}, {routine.origin.label} to {routine.destination.label}</span>
      </div>
      <div className="meter__window">
        <div className="meter__cell">
          <span>leave by</span>
          <span>
            <Seg value={leave ? leave.clock.padStart(5, " ") : " 8:88"} />
            <span className="meter__unit">{leave?.period ?? usual.period}</span>
          </span>
        </div>
        <div className="meter__cell" style={{ textAlign: "right" }}>
          <span>fare</span>
          <span>
            <span className="rupee">₹</span>
            <Seg size="md" value={f ? String(Math.round(Number(f.leave_by_price))).padStart(3, " ") : "888"} />
          </span>
        </div>
      </div>
      {f && (
        <p className="meter__note">
          {saving > 0 ? (
            <>Leaving at {leave!.clock} instead of {usual.clock} costs <b>₹{saving} less</b>.</>
          ) : (
            <>Your usual {usual.clock} is already the best time to go.</>
          )}{" "}
          {late > 0 && <>Leave 15 minutes late and it's about ₹{late} more.</>}
          <span className="tiny" style={{ display: "block", color: "#8f968c", marginTop: 6 }}>
            {fromHistory > 0 ? `Based on fares you've seen on this route.` : `Based on current prices. It gets sharper as LeaveBy logs your fares.`}
          </span>
        </p>
      )}
    </section>
  );
}

function FareStrip({ f }: { f: Forecast }) {
  const [picked, setPicked] = useState<string>(f.leave_by);
  const prices = f.slots.map((s) => Number(s.price));
  const lo = Math.min(...prices);
  const hi = Math.max(...prices);
  const pickedSlot = f.slots.find((s) => s.time === picked) ?? f.slots[0];
  const usualMin = minutesOf(f.usual_time);

  const kind = (t: string) => {
    if (t === f.leave_by) return "bar--pick";
    if (t === f.usual_time) return "bar--usual";
    return minutesOf(t) > usualMin ? "bar--late" : "bar--early";
  };

  return (
    <section className="card strip">
      <div className="spread">
        <h2 className="h2">Fare by when you leave</h2>
      </div>
      <div className="strip__readout">
        <span>
          Leave at <b>{clockText(pickedSlot.time)}</b>
        </span>
        <span>
          about <b>{rupees(pickedSlot.price)}</b>
        </span>
      </div>
      <div className="strip__bars" role="group" aria-label="Expected fare for each departure time">
        {f.slots.map((s) => {
          const h = hi === lo ? 60 : 22 + ((Number(s.price) - lo) / (hi - lo)) * 78;
          return (
            <button key={s.time} className={`bar ${kind(s.time)}`} style={{ height: `${h}%` }} aria-pressed={picked === s.time}
              aria-label={`Leave at ${clockText(s.time)}, about ${rupees(s.price)}`} onClick={() => setPicked(s.time)} />
          );
        })}
      </div>
      <div className="strip__axis" aria-hidden="true">
        {f.slots.map((s, i) => <span key={s.time}>{i % 3 === 0 ? clock(s.time).clock : ""}</span>)}
      </div>
      <div className="keys">
        <span><i style={{ background: "var(--hood)" }} />Best time</span>
        <span><i style={{ background: "var(--ink)" }} />Your usual</span>
        <span><i style={{ background: "#e7a58c" }} />Later</span>
      </div>
    </section>
  );
}

function RideRow({ q, best, onBook }: { q: Quote; best: boolean; onBook: (q: Quote) => void }) {
  return (
    <div className={`ride ${best ? "ride--best" : ""}`}>
      <span className={`ride__icon ${q.vehicle_type === "auto" ? "ride__icon--auto" : ""}`}>
        {q.vehicle_type === "auto" ? <AutoIcon /> : <BikeIcon />}
      </span>
      <span className="ride__what">
        <strong>{q.provider === "mock_meter" ? providerName(q.provider) : `${providerName(q.provider)} ${vehicleName(q.vehicle_type).toLowerCase()}`}</strong>
        <small>{q.eta_minutes} min away. {PROVIDERS[q.provider]?.how ?? (q.bookable ? "Books in LeaveBy" : "Estimate only")}</small>
        {best && <span className="tag">Cheapest auto</span>}
      </span>
      <span className="ride__price">
        <b>{rupees(q.price)}</b>
        {q.bookable ? (
          <button className="btn btn--small" onClick={() => onBook(q)}>Book</button>
        ) : (
          <span className="tiny muted">Estimate</span>
        )}
      </span>
    </div>
  );
}

function BookSheet({ q, onClose }: { q: Quote; onClose: (booked: boolean) => void }) {
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<Booking | null>(null);
  const [err, setErr] = useState("");

  const confirm = async () => {
    setBusy(true);
    setErr("");
    try {
      setDone(await api.book(q.id));
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="scrim" role="dialog" aria-modal="true" aria-labelledby="book-title" onClick={() => onClose(Boolean(done))}>
      <div className="sheet" onClick={(e) => e.stopPropagation()}>
        {done ? (
          <>
            <h2 id="book-title" className="h1" style={{ fontSize: 26 }}>Auto booked</h2>
            <div className="ticket">
              <div className="spread"><span className="muted">Reference</span><strong>{done.reference}</strong></div>
              <div className="spread"><span className="muted">Fare</span><strong>{rupees(done.price)}</strong></div>
              {done.alt_price && Number(done.alt_price) > Number(done.price) && (
                <div className="spread"><span className="muted">Next cheapest was</span><span>{rupees(done.alt_price)}</span></div>
              )}
            </div>
            {done.simulated && (
              <p className="note">This is a practice booking. LeaveBy's ride providers are still demo ones, so no auto is on its way.</p>
            )}
            <button className="btn" onClick={() => onClose(true)}>Done</button>
          </>
        ) : (
          <>
            <h2 id="book-title" className="h1" style={{ fontSize: 26 }}>Book this auto?</h2>
            <div className="ticket">
              <div className="spread"><span className="muted">{providerName(q.provider)}</span><strong>{rupees(q.price)}</strong></div>
              <div className="spread"><span className="muted">Pickup in</span><span>about {q.eta_minutes} min</span></div>
            </div>
            {err && <p className="error">{err}</p>}
            <div className="stack">
              <button className="btn" onClick={confirm} disabled={busy}>{busy ? "Booking" : `Book for ${rupees(q.price)}`}</button>
              <button className="btn btn--ghost" onClick={() => onClose(false)}>Not now</button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

export default function Today() {
  const { user, routines } = useApp();
  const active = useMemo(() => (routines ?? []).filter((r) => r.active), [routines]);
  const [routineId, setRoutineId] = useState<number | null>(null);
  const routine = active.find((r) => r.id === routineId) ?? active[0];
  const ride = routine ? nextRide(routine) : null;
  const [f, setF] = useState<Forecast | null>(null);
  const [quotes, setQuotes] = useState<Quote[] | null>(null);
  const [loadingQuotes, setLoadingQuotes] = useState(false);
  const [err, setErr] = useState("");
  const [booking, setBooking] = useState<Quote | null>(null);
  const [booked, setBooked] = useState(false);

  useEffect(() => {
    if (!routine || !ride) return;
    setF(null);
    setErr("");
    api.forecast(routine.id, ride.iso).then(setF).catch((e) => setErr(e.message));
  }, [routine?.id, ride?.iso]);

  const refresh = useCallback(async () => {
    if (!routine) return;
    setLoadingQuotes(true);
    setErr("");
    try {
      setQuotes(await api.quotes(routine.id));
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setLoadingQuotes(false);
    }
  }, [routine]);

  useEffect(() => {
    setQuotes(null);
    setBooked(false);
    if (ride?.isToday) refresh();
  }, [routine?.id]);

  if (routines === null) return <main className="page"><p className="muted">Loading your commute</p></main>;

  if (!routine)
    return (
      <main className="page">
        <h1 className="h1">{greeting(user?.name)}</h1>
        <div className="card">
          <h2 className="h2">{routines.length ? "All your routines are paused" : "No daily ride yet"}</h2>
          <p className="p muted">Add the trip you take most days, and LeaveBy will start telling you the cheapest time to leave.</p>
          <Link className="btn" to={routines.length ? "/routines" : "/setup"}>{routines.length ? "Open routines" : "Add my daily ride"}</Link>
        </div>
      </main>
    );

  const cheapestAuto = quotes?.find((q) => q.vehicle_type === "auto");

  return (
    <main className="page">
      <header className="stack" style={{ gap: 4 }}>
        <p className="p muted">{greeting(user?.name)}</p>
        <h1 className="h1">{ride ? `${ride.label}'s ride` : "No ride scheduled"}</h1>
        {active.length > 1 && (
          <div className="row" style={{ flexWrap: "wrap", gap: 8, marginTop: 8 }} role="group" aria-label="Routine">
            {active.map((r) => (
              <button key={r.id} className="day" style={{ padding: "0 14px", width: "auto" }} aria-pressed={r.id === routine.id} onClick={() => setRoutineId(r.id)}>
                {r.destination.label}
              </button>
            ))}
          </div>
        )}
      </header>

      {ride ? (
        <>
          <Meter routine={routine} f={f} when={ride.label} />
          {f && <FareStrip key={`${f.routine_id}-${f.date}`} f={f} />}

          <section className="stack">
            <div className="spread">
              <h2 className="h2">{ride.isToday ? "Rides right now" : "Prices right now"}</h2>
              <button className="link" onClick={refresh} disabled={loadingQuotes}>{loadingQuotes ? "Checking" : quotes ? "Refresh" : "Check prices"}</button>
            </div>
            {booked && <p className="note">Booked. Have a good day.</p>}
            {quotes && (
              <div className="rides">
                {quotes.map((q) => <RideRow key={q.id} q={q} best={q === cheapestAuto} onBook={setBooking} />)}
              </div>
            )}
            {!quotes && !loadingQuotes && <p className="p muted small">Check prices when you're nearly ready to go. Every check also teaches LeaveBy your route's real prices.</p>}
          </section>
        </>
      ) : (
        <div className="card">
          <p className="p">This routine doesn't run on any day. Pick its days in Routines.</p>
        </div>
      )}

      <Link className="card" to="/checkin" style={{ textDecoration: "none", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
        <span className="stack" style={{ gap: 2 }}>
          <strong>Plan tomorrow</strong>
          <span className="small muted">Going as usual, a different time, or a day off</span>
        </span>
        <span aria-hidden="true" style={{ color: "var(--auto)", fontWeight: 700 }}>Open</span>
      </Link>

      {err && <p className="error">{err}</p>}
      <p className="demo-banner">Fares come from demo providers while LeaveBy is in development.</p>

      {booking && (
        <BookSheet q={booking} onClose={(ok) => {
          setBooking(null);
          if (ok) {
            setBooked(true);
            setQuotes(null);
          }
        }} />
      )}
    </main>
  );
}
