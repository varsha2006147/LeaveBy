// Thin client for the LeaveBy API. Every call sends X-User-Id (stage-1 dev auth).

export const API_URL = (import.meta.env.VITE_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export type User = { id: number; name: string; phone: string };
export type Place = { id: number; label: string; address: string; lat: string; lng: string };
export type Day = "mon" | "tue" | "wed" | "thu" | "fri" | "sat" | "sun";
export type Routine = {
  id: number;
  name: string;
  origin: Place;
  destination: Place;
  departure_time: string; // "08:15:00"
  days: Day[];
  active: boolean;
};
export type Quote = {
  id: number;
  provider: string;
  vehicle_type: string;
  price: string;
  eta_minutes: number;
  bookable: boolean;
  distance_km: string;
  fetched_at: string;
};
export type Slot = { time: string; price: string; source: "history" | "estimate"; samples: number };
export type Forecast = {
  routine_id: number;
  date: string;
  usual_time: string;
  usual_price: string;
  leave_by: string;
  leave_by_price: string;
  saving: string;
  late_time: string;
  late_price: string;
  slots: Slot[];
};
export type Booking = {
  id: number;
  routine_id: number | null;
  provider: string;
  vehicle_type: string;
  price: string;
  alt_price: string | null;
  reference: string;
  simulated: boolean;
  created_at: string;
};
export type Summary = { month: string; rides: number; spent: string; saved: string; average_fare: string | null };
export type SearchResult = { name: string; address: string; lat: string; lng: string };
export type Reminders = { checkin_time: string; remind_minutes: number; devices: number };
export type CheckIn = {
  routine: Routine;
  day: string;
  status: "pending" | "going" | "skipped";
  departure_time: string;
  is_override: boolean;
  planned_leave_by: string | null;
};

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

const USER_KEY = "leaveby.user";

export function savedUser(): User | null {
  try {
    return JSON.parse(localStorage.getItem(USER_KEY) ?? "null");
  } catch {
    return null;
  }
}

export function saveUser(user: User | null) {
  try {
    if (user) localStorage.setItem(USER_KEY, JSON.stringify(user));
    else localStorage.removeItem(USER_KEY);
  } catch {
    /* private mode: stays signed in for this tab only */
  }
}

async function request<T>(path: string, init: { method?: string; body?: unknown } = {}): Promise<T> {
  const headers: Record<string, string> = {};
  const user = savedUser();
  if (user) headers["X-User-Id"] = String(user.id);
  if (init.body !== undefined) headers["Content-Type"] = "application/json";
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      method: init.method ?? "GET",
      headers,
      body: init.body !== undefined ? JSON.stringify(init.body) : undefined,
    });
  } catch {
    throw new ApiError(0, "Can't reach LeaveBy. Check your connection and that the server is running.");
  }
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const d = data?.detail;
    throw new ApiError(res.status, typeof d === "string" ? d : Array.isArray(d) ? d[0]?.msg ?? "Check the details and try again." : `Something went wrong (${res.status}).`);
  }
  return data as T;
}

export const api = {
  signIn: (phone: string) => request<User>("/users/session", { method: "POST", body: { phone } }),
  signUp: (name: string, phone: string) => request<User>("/users", { method: "POST", body: { name, phone } }),

  places: () => request<Place[]>("/places"),
  addPlace: (p: Omit<Place, "id">) => request<Place>("/places", { method: "POST", body: p }),
  searchPlaces: (q: string, near?: { lat: number; lng: number }) => {
    const params = new URLSearchParams({ q });
    if (near) {
      params.set("near_lat", String(near.lat));
      params.set("near_lng", String(near.lng));
    }
    return request<SearchResult[]>(`/places/search?${params}`);
  },

  routines: () => request<Routine[]>("/routines"),
  addRoutine: (r: { name: string; origin_place_id: number; destination_place_id: number; departure_time: string; days: Day[] }) =>
    request<Routine>("/routines", { method: "POST", body: r }),
  updateRoutine: (id: number, changes: Partial<{ departure_time: string; days: Day[]; active: boolean; name: string }>) =>
    request<Routine>(`/routines/${id}`, { method: "PATCH", body: changes }),
  deleteRoutine: (id: number) => request<void>(`/routines/${id}`, { method: "DELETE" }),

  forecast: (id: number, day?: string) => request<Forecast>(`/routines/${id}/forecast${day ? `?day=${day}` : ""}`),
  quotes: (id: number) => request<Quote[]>(`/routines/${id}/quotes`, { method: "POST" }),
  book: (quoteId: number) => request<Booking>(`/quotes/${quoteId}/book`, { method: "POST" }),
  bookings: () => request<Booking[]>("/bookings"),
  summary: () => request<Summary>("/bookings/summary"),

  reminders: () => request<Reminders>("/me/reminders"),
  updateReminders: (r: Partial<{ checkin_time: string; remind_minutes: number }>) =>
    request<Reminders>("/me/reminders", { method: "PATCH", body: r }),
  pushKey: () => request<{ key: string }>("/push/public-key"),
  subscribe: (s: { endpoint: string; keys: { p256dh: string; auth: string } }) =>
    request<{ ok: boolean }>("/push/subscriptions", { method: "POST", body: s }),
  unsubscribe: (endpoint: string) =>
    request<void>(`/push/subscriptions?endpoint=${encodeURIComponent(endpoint)}`, { method: "DELETE" }),
  testPush: () => request<{ sent: number }>("/push/test", { method: "POST" }),
  checkins: (day?: string) => request<CheckIn[]>(`/checkins${day ? `?day=${day}` : ""}`),
  answerCheckin: (routineId: number, day: string, body: { status: "going" | "skipped"; departure_time?: string | null }) =>
    request<CheckIn>(`/checkins/${routineId}/${day}`, { method: "PUT", body }),
};
