import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { Chat } from "./Chat";
import { Dashboard } from "./Dashboard";
import { Home } from "./Home";
import "@fontsource-variable/plus-jakarta-sans";
import "./styles.css";

/** For visitors: a page with the mascot, and the same chat in full screen. */
function VisitorSite() {
  const [fullScreen, setFullScreen] = useState(location.hash === "#chat");
  useEffect(() => {
    const update = () => setFullScreen(location.hash === "#chat");
    addEventListener("hashchange", update);
    return () => removeEventListener("hashchange", update);
  }, []);
  return fullScreen
    ? <Chat onClose={() => { location.hash = ""; }} />
    : <Home onExpand={() => { location.hash = "chat"; }} />;
}

// Two separate interfaces: /dashboard is for the company, everything else is for visitors.
const forCompany = location.pathname.replace(/\/$/, "") === "/dashboard";
document.title = forCompany ? "Alumnx Assistant Analytics" : "Alumnx AI Assistant";
createRoot(document.getElementById("root")!).render(<StrictMode>{forCompany ? <Dashboard /> : <VisitorSite />}</StrictMode>);
