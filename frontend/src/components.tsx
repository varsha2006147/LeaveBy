import { useEffect, useRef, useState } from "react";
import { NavLink } from "react-router-dom";
import { api, type SearchResult } from "./api";

/** Seven-segment digits, with the unlit "8"s showing through like a real meter. */
export function Seg({ value, size = "xl", ghost }: { value: string; size?: "xl" | "md"; ghost?: string }) {
  const g = ghost ?? value.replace(/[0-9 ]/g, "8");
  return (
    <span className={`seg seg--${size}`} aria-label={value}>
      <span className="seg__ghost" aria-hidden="true">{g}</span>
      <span className="seg__lit" aria-hidden="true">{value.replace(/ /g, "!")}</span>
    </span>
  );
}

export const AutoIcon = () => (
  <svg width="26" height="26" viewBox="0 0 32 32" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" aria-hidden="true">
    <path d="M5 21V12c0-3 2-5 5-5h9c3 0 5 2 6 5l2 5v4H5z" />
    <path d="M5 15h22" />
    <path d="M14 7v8" />
    <circle cx="10" cy="22" r="2.6" fill="var(--paper)" />
    <circle cx="23" cy="22" r="2.6" fill="var(--paper)" />
  </svg>
);

export const BikeIcon = () => (
  <svg width="26" height="26" viewBox="0 0 32 32" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <circle cx="8" cy="21" r="4.5" /><circle cx="24" cy="21" r="4.5" />
    <path d="M8 21l5-8h7l4 8M13 13l-2-3h-3M20 13l-1-4h3" />
  </svg>
);

const Arrow = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
    <path d="M2 8h11M9 4l4 4-4 4" />
  </svg>
);

export function Path({ from, to }: { from: string; to: string }) {
  return (
    <span className="routine__path">
      {from} <Arrow /> {to}
    </span>
  );
}

/** Search OpenStreetMap places (through our API) and pick one. */
export function PlaceSearch({
  label,
  placeholder,
  value,
  onChange,
}: {
  label: string;
  placeholder: string;
  value: SearchResult | null;
  onChange: (p: SearchResult | null) => void;
}) {
  const [q, setQ] = useState("");
  const [results, setResults] = useState<SearchResult[]>([]);
  const [err, setErr] = useState("");
  const timer = useRef<number | undefined>(undefined);

  useEffect(() => {
    window.clearTimeout(timer.current);
    if (q.trim().length < 3) {
      setResults([]);
      return;
    }
    timer.current = window.setTimeout(() => {
      api
        .searchPlaces(q.trim(), { lat: 12.9716, lng: 77.5946 })
        .then((r) => {
          setResults(r);
          setErr(r.length ? "" : "No matches. Try a landmark or area name.");
        })
        .catch((e) => setErr(e.message));
    }, 400);
    return () => window.clearTimeout(timer.current);
  }, [q]);

  if (value)
    return (
      <div className="field">
        <span className="label">{label}</span>
        <div className="chosen">
          <div>
            <strong>{value.name}</strong>
            <small>{value.address}</small>
          </div>
          <button type="button" className="link" onClick={() => onChange(null)}>Change</button>
        </div>
      </div>
    );

  return (
    <label className="field">
      <span className="label">{label}</span>
      <input className="input" placeholder={placeholder} value={q} onChange={(e) => setQ(e.target.value)} autoComplete="off" />
      {results.length > 0 && (
        <ul className="results">
          {results.map((r) => (
            <li key={`${r.lat},${r.lng}`}>
              <button
                type="button"
                onClick={() => {
                  onChange(r);
                  setQ("");
                  setResults([]);
                }}
              >
                {r.name}
                <small>{r.address}</small>
              </button>
            </li>
          ))}
        </ul>
      )}
      {err && <span className="tiny muted">{err}</span>}
    </label>
  );
}

export function TabBar() {
  const tab = (to: string, label: string, icon: React.ReactNode) => (
    <NavLink to={to} end className={({ isActive }) => (isActive ? "active" : "")}>
      {icon}
      {label}
    </NavLink>
  );
  return (
    <footer className="tabbar">
      <nav aria-label="Main">
        {tab("/", "Today", (
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><circle cx="12" cy="13" r="8" /><path d="M12 9v4l2.5 2M9 2h6" /></svg>
        ))}
        {tab("/routines", "Routines", (
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M4 7h16M4 12h16M4 17h10" /></svg>
        ))}
        {tab("/rides", "Rides", (
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M4 4h16v16l-3-2-3 2-2-2-2 2-3-2-3 2z" /><path d="M8 9h8M8 13h5" /></svg>
        ))}
      </nav>
    </footer>
  );
}
