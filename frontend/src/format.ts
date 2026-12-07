import type { Day, Routine } from "./api";

export const DAYS: Day[] = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
export const DAY_SHORT: Record<Day, string> = { mon: "M", tue: "T", wed: "W", thu: "T", fri: "F", sat: "S", sun: "S" };
export const DAY_NAME: Record<Day, string> = {
  mon: "Monday", tue: "Tuesday", wed: "Wednesday", thu: "Thursday", fri: "Friday", sat: "Saturday", sun: "Sunday",
};
const WEEKDAYS: Day[] = ["mon", "tue", "wed", "thu", "fri"];

/** "08:15:00" -> { clock: "8:15", period: "am" } */
export function clock(t: string) {
  const [h, m] = t.split(":").map(Number);
  return { clock: `${h % 12 === 0 ? 12 : h % 12}:${String(m).padStart(2, "0")}`, period: h < 12 ? "am" : "pm" };
}
export const clockText = (t: string) => {
  const c = clock(t);
  return `${c.clock} ${c.period}`;
};

export const rupees = (v: string | number) => `₹${Math.round(Number(v))}`;

export function daysText(days: Day[]) {
  if (days.length === 7) return "Every day";
  if (days.length === 5 && WEEKDAYS.every((d) => days.includes(d))) return "Weekdays";
  if (days.length === 2 && days.includes("sat") && days.includes("sun")) return "Weekends";
  return days.map((d) => DAY_NAME[d].slice(0, 3)).join(", ");
}

/** Today in India as YYYY-MM-DD, and which weekday it is. */
export function todayIST(offsetDays = 0) {
  const now = new Date(Date.now() + offsetDays * 86400000);
  const parts = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata", year: "numeric", month: "2-digit", day: "2-digit", weekday: "short" })
    .formatToParts(now);
  const get = (t: string) => parts.find((p) => p.type === t)?.value ?? "";
  return { iso: `${get("year")}-${get("month")}-${get("day")}`, day: get("weekday").toLowerCase().slice(0, 3) as Day };
}

export function nowMinutesIST() {
  const s = new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Kolkata", hour: "2-digit", minute: "2-digit", hour12: false }).format(new Date());
  const [h, m] = s.split(":").map(Number);
  return h * 60 + m;
}

export const minutesOf = (t: string) => {
  const [h, m] = t.split(":").map(Number);
  return h * 60 + m;
};

/**
 * The next commute to show: today's if it hasn't left yet (or within the last hour),
 * otherwise the next day it runs.
 */
export function nextRide(routine: Routine) {
  const nowMin = nowMinutesIST();
  for (let offset = 0; offset < 8; offset++) {
    const d = todayIST(offset);
    if (!routine.days.includes(d.day)) continue;
    if (offset === 0 && nowMin > minutesOf(routine.departure_time) + 60) continue;
    const label = offset === 0 ? "Today" : offset === 1 ? "Tomorrow" : DAY_NAME[d.day];
    return { iso: d.iso, label, isToday: offset === 0 };
  }
  return null;
}

export const PROVIDERS: Record<string, { name: string; how: string }> = {
  mock_meter: { name: "Meter auto", how: "Books in LeaveBy" },
  mock_surge: { name: "Ride app", how: "Estimate. Book in their app" },
};
export const providerName = (p: string) => PROVIDERS[p]?.name ?? p.replace(/_/g, " ");
export const vehicleName = (v: string) => ({ auto: "Auto", bike: "Bike taxi", cab: "Cab" })[v] ?? v;

export function greeting(name?: string) {
  const m = nowMinutesIST();
  const part = m < 12 * 60 ? "Good morning" : m < 17 * 60 ? "Good afternoon" : "Good evening";
  return name ? `${part}, ${name.split(" ")[0]}` : part;
}
