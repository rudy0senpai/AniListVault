import React, { useEffect } from "react";
import { createRoot } from "react-dom/client";
import App from "./App.jsx";
import TopBar from "./TopBar.jsx";
import { useLibrary } from "./bridge.js";
import SettingsSurface from "./LiquidSettings.jsx";
import "./index.css";
import "./midnight.css";

function TopBarSurface() {
  const { bridge } = useLibrary();
  const surface = new URLSearchParams(window.location.search).get("surface") || "all";
  useEffect(() => {
    document.documentElement.classList.add("av-topbar-document");
    return () => document.documentElement.classList.remove("av-topbar-document");
  }, []);
  return <TopBar bridge={bridge} surface={surface} />;
}

function SettingsSurfaceRoot() {
  const { bridge } = useLibrary();
  useEffect(() => {
    const prevHtmlBg = document.documentElement.style.background;
    const prevBodyBg = document.body.style.background;
    document.documentElement.style.background = "transparent";
    document.body.style.background = "transparent";
    document.documentElement.classList.add("av-settings-document");
    return () => {
      document.documentElement.style.background = prevHtmlBg;
      document.body.style.background = prevBodyBg;
      document.documentElement.classList.remove("av-settings-document");
    };
  }, []);
  return <SettingsSurface
    bridge={bridge}
    onApply={() => {}}
    onClose={() => bridge?.closeSettings?.()}
    onAction={() => {}}
  />;
}

const surface = new URLSearchParams(window.location.search).get("surface");
createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    {surface === "toolbar" ? <TopBarSurface />
    : surface === "nav" ? <TopBarSurface />
    : surface === "settings" ? <SettingsSurfaceRoot />
    : <App />}
  </React.StrictMode>,
);
