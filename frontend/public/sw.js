/*
  LeaveBy service worker: shows reminders and handles their buttons, even when the app is closed.

  The server sends a JSON payload: { type, title, body, tag, url, actions, token, api }.
  - "going" / "skip" (night check-in) and "book" (morning alert) call the API with the
    one-time token from the payload, so no login is needed and nothing opens.
  - Tapping the notification itself opens the app at `url`.
*/
const ICON = "/favicon.svg";

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));

self.addEventListener("push", (event) => {
  let data = {};
  try {
    data = event.data ? event.data.json() : {};
  } catch {
    data = { title: "LeaveBy", body: event.data ? event.data.text() : "" };
  }
  const morning = data.type === "morning";
  event.waitUntil(
    self.registration.showNotification(data.title || "LeaveBy", {
      body: data.body || "",
      icon: ICON,
      badge: ICON,
      tag: data.tag,
      renotify: true,
      // The morning alert stays on screen until dealt with, and buzzes like an alarm would.
      requireInteraction: morning,
      vibrate: morning ? [400, 200, 400, 200, 400] : [200],
      actions: (data.actions || []).slice(0, 2),
      data,
    }),
  );
});

async function callAction(data, action) {
  const res = await fetch(`${data.api}/notifications/action`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token: data.token, action }),
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof body.detail === "string" ? body.detail : "That didn't work. Open LeaveBy.");
  return body.message;
}

async function openApp(url) {
  const all = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
  for (const c of all) {
    if ("focus" in c) {
      await c.navigate(url).catch(() => {});
      return c.focus();
    }
  }
  return self.clients.openWindow(url);
}

self.addEventListener("notificationclick", (event) => {
  const n = event.notification;
  const data = n.data || {};
  n.close();

  if (!event.action || !data.token) {
    event.waitUntil(openApp(data.url || "/"));
    return;
  }

  event.waitUntil(
    callAction(data, event.action)
      .then((message) =>
        self.registration.showNotification(event.action === "book" ? "Auto booked" : "LeaveBy", {
          body: message,
          icon: ICON,
          tag: data.tag,
          data: { url: event.action === "book" ? "/rides" : "/" },
        }),
      )
      .catch((err) =>
        self.registration.showNotification("Couldn't do that", {
          body: err.message,
          icon: ICON,
          tag: data.tag,
          data: { url: data.url || "/" },
        }),
      ),
  );
});
