import { useEffect, useState } from "react";
import { api, type Reminders } from "../api";
import { clockText } from "../format";
import { currentSubscription, disableReminders, enableReminders, needsHomeScreen, pushSupported } from "../push";

const LEADS = [5, 10, 15, 20];

export default function RemindersCard() {
  const [settings, setSettings] = useState<Reminders | null>(null);
  const [on, setOn] = useState<boolean | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ text: string; error?: boolean } | null>(null);

  useEffect(() => {
    api.reminders().then(setSettings).catch(() => {});
    currentSubscription().then((s) => setOn(Boolean(s))).catch(() => setOn(false));
  }, []);

  const save = async (changes: Partial<{ checkin_time: string; remind_minutes: number }>) => {
    try {
      setSettings(await api.updateReminders(changes));
    } catch (e) {
      setMsg({ text: (e as Error).message, error: true });
    }
  };

  const toggle = async () => {
    setBusy(true);
    setMsg(null);
    try {
      if (on) {
        await disableReminders();
        setOn(false);
        setMsg({ text: "Reminders are off on this phone." });
      } else {
        await enableReminders();
        setOn(true);
        setMsg({ text: "Reminders are on. Send a test to see how they look." });
      }
      setSettings(await api.reminders());
    } catch (e) {
      setMsg({ text: (e as Error).message, error: true });
    } finally {
      setBusy(false);
    }
  };

  const test = async () => {
    setMsg(null);
    try {
      await api.testPush();
      setMsg({ text: "Sent. It should arrive in a few seconds." });
    } catch (e) {
      setMsg({ text: (e as Error).message, error: true });
    }
  };

  return (
    <section className="card">
      <div className="spread">
        <div className="stack" style={{ gap: 2 }}>
          <h2 className="h2">Reminders</h2>
          <span className="small muted">{on ? "On for this phone" : "Off on this phone"}</span>
        </div>
        {pushSupported() && on !== null && (
          <button className={`btn btn--small ${on ? "btn--ghost" : ""}`} onClick={toggle} disabled={busy}>
            {busy ? "One moment" : on ? "Turn off" : "Turn on"}
          </button>
        )}
      </div>

      {needsHomeScreen() && (
        <p className="note">On iPhone, add LeaveBy to your Home Screen first: tap Share, then Add to Home Screen, and open it from there.</p>
      )}
      {!pushSupported() && !needsHomeScreen() && <p className="note">This browser can't show reminders. Chrome on Android works best.</p>}

      {settings && (
        <div className="stack" style={{ gap: 14 }}>
          <label className="spread">
            <span className="stack" style={{ gap: 2 }}>
              <strong>Night check-in</strong>
              <span className="tiny muted">"Going tomorrow?" with Yes and Skip buttons</span>
            </span>
            <input className="input" type="time" style={{ width: 130, height: 44, fontSize: 16 }} value={settings.checkin_time.slice(0, 5)}
              aria-label="Night check-in time" onChange={(e) => e.target.value && save({ checkin_time: e.target.value })} />
          </label>
          <div className="stack" style={{ gap: 8 }}>
            <span className="stack" style={{ gap: 2 }}>
              <strong>Morning alert</strong>
              <span className="tiny muted">Fresh fares and a Book button, this long before your leave-by time</span>
            </span>
            <div className="row" role="group" aria-label="Minutes before leave-by">
              {LEADS.map((m) => (
                <button key={m} className="day" style={{ flex: 1 }} aria-pressed={settings.remind_minutes === m} onClick={() => save({ remind_minutes: m })}>
                  {m} min
                </button>
              ))}
            </div>
          </div>
          {on && <button className="link" style={{ justifySelf: "start" }} onClick={test}>Send a test reminder</button>}
          <span className="tiny muted">
            Check-in at {clockText(settings.checkin_time)} on the night before each ride. {settings.devices} device{settings.devices === 1 ? "" : "s"} get reminders.
          </span>
        </div>
      )}
      {msg && <p className={msg.error ? "error" : "small"} style={msg.error ? undefined : { color: "var(--auto)", margin: 0 }}>{msg.text}</p>}
    </section>
  );
}
