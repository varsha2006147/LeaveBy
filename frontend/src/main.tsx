import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "@fontsource-variable/familjen-grotesk";
import "./styles.css";
import App from "./App";
import { registerWorker } from "./push";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);

// The service worker shows reminders even when LeaveBy is closed.
registerWorker().catch(() => {});
