import {
  rarityClass,
  rarityEffectClass,
  rarityEmblem,
  rarityStyle,
} from "./rarityPresentation.js";

export const localizedStatus = (status, t) => {
  const key = String(status || "").trim().toLowerCase().replaceAll("_", " ");
  const labels = {
    "plan to watch": "Plan to Watch", "plan to read": "Plan to Read",
    watching: "Watching", reading: "Reading", completed: "Completed",
    "on hold": "On Hold", hold: "On Hold", dropped: "Dropped",
    rewatching: "Rewatching", rereading: "Rereading",
  };
  return t(labels[key] || status);
};

const statusClass = (status = "") => {
  const s = String(status).toLowerCase();
  if (s.includes("complete")) return "pill--completed";
  if (s.includes("reread")) return "pill--rereading";
  if (s.includes("plan")) return "pill--planning";
  if (s.includes("watch") || s.includes("read")) return "pill--watching";
  if (s.includes("hold") || s.includes("pause")) return "pill--paused";
  if (s.includes("drop")) return "pill--dropped";
  return "pill--paused";
};

const tierClass = (tier = "") => {
  const t = String(tier).trim().toUpperCase();
  return ["SSS", "SS", "S", "A", "B", "C", "D", "E", "F"].includes(t) ? `pill--tier-${t}` : "";
};

export function Pills({ item, t }) {
  return <div className="av-pills">
    {item.status && <span className={`pill ${statusClass(item.status)}`}>{localizedStatus(item.status, t)}</span>}
    {item.tier && <span
      className={`pill pill--tier av-tier-badge ${tierClass(item.tier)} ${rarityClass(item.tier)} ${rarityEffectClass(item.tier)}`}
      style={rarityStyle(item.tier)}
      aria-label={`${t("Tier")} ${item.tier}`}
    >
      <span className="av-tier-emblem" aria-hidden="true">{rarityEmblem(item.tier)}</span>
      <span className="av-tier-label">{item.tier}</span>
    </span>}
    {item.favorite && <span className="pill pill--fav">★ {t("Favorite")}</span>}
  </div>;
}

export function Section({ title, rows, t }) {
  const visible = rows.filter(([, v]) => v !== undefined && v !== null && v !== "" && !(Array.isArray(v) && !v.length));
  if (!visible.length) return null;
  const displayValue = (key, value) => {
    if (key === "Status") return localizedStatus(value, t);
    if (key === "Favorite") return t(String(value));
    return Array.isArray(value) ? value.join(", ") : String(value);
  };
  return <section className="av-section">
    <h3>{t(title)}</h3>
    <dl>{visible.map(([key, value]) => <div className="av-row" key={key}><dt>{t(key)}</dt><dd>{displayValue(key, value)}</dd></div>)}</dl>
  </section>;
}