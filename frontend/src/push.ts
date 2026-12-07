// Turning reminders on: service worker + notification permission + Web Push subscription.
import { api } from "./api";

export const pushSupported = () =>
  "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;

/** iPhones only deliver web notifications to apps added to the Home Screen. */
export const needsHomeScreen = () =>
  /iphone|ipad|ipod/i.test(navigator.userAgent) &&
  !(window.matchMedia("(display-mode: standalone)").matches || (navigator as { standalone?: boolean }).standalone);

function keyToBytes(base64url: string) {
  const pad = "=".repeat((4 - (base64url.length % 4)) % 4);
  const raw = atob((base64url + pad).replace(/-/g, "+").replace(/_/g, "/"));
  return Uint8Array.from(raw, (c) => c.charCodeAt(0));
}

export async function registerWorker() {
  if (!("serviceWorker" in navigator)) return null;
  return navigator.serviceWorker.register("/sw.js");
}

export async function currentSubscription() {
  if (!pushSupported()) return null;
  const reg = await navigator.serviceWorker.getRegistration();
  return reg ? reg.pushManager.getSubscription() : null;
}

export async function enableReminders() {
  if (!pushSupported()) throw new Error("This browser can't show reminders. Try Chrome on Android, or add LeaveBy to your iPhone's Home Screen.");
  const permission = await Notification.requestPermission();
  if (permission !== "granted") throw new Error("Notifications are blocked. Allow them for LeaveBy in your browser's site settings.");
  const reg = (await navigator.serviceWorker.getRegistration()) ?? (await registerWorker());
  if (!reg) throw new Error("Couldn't start the reminder service.");
  await navigator.serviceWorker.ready;
  const { key } = await api.pushKey();
  const sub =
    (await reg.pushManager.getSubscription()) ??
    (await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: keyToBytes(key) }));
  const json = sub.toJSON() as { endpoint: string; keys: { p256dh: string; auth: string } };
  await api.subscribe({ endpoint: json.endpoint, keys: json.keys });
}

export async function disableReminders() {
  const sub = await currentSubscription();
  if (!sub) return;
  await api.unsubscribe(sub.endpoint).catch(() => {});
  await sub.unsubscribe();
}
