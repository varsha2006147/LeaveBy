import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError } from "../api";
import { Seg } from "../components";
import { useApp } from "../state";

export default function Welcome() {
  const { setUser } = useApp();
  const navigate = useNavigate();
  const [phone, setPhone] = useState("");
  const [name, setName] = useState("");
  const [needsName, setNeedsName] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const digits = phone.replace(/\D/g, "");
    if (digits.length !== 10) return setErr("Enter your 10-digit mobile number.");
    setBusy(true);
    setErr("");
    try {
      if (needsName) {
        if (!name.trim()) return setErr("Tell us your name.");
        setUser(await api.signUp(name.trim(), digits));
        navigate("/setup");
      } else {
        setUser(await api.signIn(digits));
        navigate("/");
      }
    } catch (e2) {
      if (e2 instanceof ApiError && e2.status === 404) setNeedsName(true);
      else setErr((e2 as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="welcome" style={{ minHeight: "100dvh" }}>
      <form className="page page--bare" onSubmit={submit} noValidate>
        <div className="meter meter--amber" style={{ marginTop: 24 }} aria-hidden="true">
          <div className="meter__top"><span className="meter__brand">LeaveBy</span><span>leave by</span></div>
          <div className="meter__window" style={{ gridTemplateColumns: "1fr" }}>
            <span style={{ justifySelf: "end" }}><Seg value="8:10" /></span>
          </div>
        </div>

        <div className="stack" style={{ gap: 12 }}>
          <h1 className="h1" style={{ fontSize: 38 }}>Know the minute to leave.</h1>
          <p className="p muted" style={{ fontSize: 17 }}>
            LeaveBy watches auto fares for your daily commute and tells you when leaving costs least. Then you book in one tap.
          </p>
        </div>

        <div className="push">
          <label className="field">
            <span className="label">Mobile number</span>
            <span className="prefix">
              <span>+91</span>
              <input className="input" inputMode="numeric" autoComplete="tel-national" placeholder="98765 43210" value={phone}
                onChange={(e) => { setPhone(e.target.value); setNeedsName(false); }} />
            </span>
          </label>
          {needsName && (
            <label className="field">
              <span className="label">New here. What should we call you?</span>
              <input className="input" autoComplete="given-name" value={name} onChange={(e) => setName(e.target.value)} autoFocus />
            </label>
          )}
          {err && <p className="error">{err}</p>}
          <button className="btn" disabled={busy}>{busy ? "One moment" : needsName ? "Create my account" : "Continue"}</button>
        </div>
      </form>
    </main>
  );
}
