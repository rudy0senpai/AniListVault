import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import "./liquid-glass.css"; // shared glass tokens + .glass surface (from the card UI)
import "./dashboard.css";
import "./midnight.css";


const PAL = ["#c4b5fd", "#7fe3cf", "#ffe1a0", "#f5b6d8", "#a9d6ff", "#9be3b0", "#ff8f9f", "#a58bf0"];
const STATUS_C = { planned: "#c4b5fd", active: "#7fe3cf", done: "#ffe1a0", hold: "#f5b6d8", dropped: "#a9d6ff" };
const MEDIA_C = { anime: "#c4b5fd", manga: "#7fe3cf", manhwa: "#ffe1a0", manhua: "#f5b6d8" };
const DATES = [{ value: "all", label: "All dates" }, { value: "30d", label: "Last 30 days" },
  { value: "90d", label: "Last 90 days" }, { value: "365d", label: "Last year" }];
const ACTIVITY_TYPES = [
  { value: "all", label: "All activity types" },
  { value: "started", label: "Started" },
  { value: "last_progress", label: "Last progress" },
  { value: "completed", label: "Completed" },
];
const ALL = {
  media: "all", status: "all", format: "all", genre: "all", dates: "all", year: "all",
  activity_type: "all", tier: "all", rating: "all", completion: "all", favorite: "all",
  studio: "all", author: "all", artist: "all", activity_event: "all",
};
const LocaleContext = createContext("en");
const useFormatNumber = () => {
  const locale = useContext(LocaleContext);
  return useCallback((value) => (value ?? 0).toLocaleString(locale), [locale]);
};
const monthLabel = (yearMonth, locale) => {
  const match = /^(\d{4})-(\d{2})$/.exec(String(yearMonth || ""));
  return match
    ? new Intl.DateTimeFormat(locale, { month: "short", year: "numeric" }).format(new Date(Number(match[1]), Number(match[2]) - 1, 1))
    : String(yearMonth || "");
};
const formatDate = (value, format) => {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(value || ""));
  if (!match) return value;
  const [, year, month, day] = match;
  if (format === "MM/DD/YYYY") return `${month}/${day}/${year}`;
  if (format === "YYYY-MM-DD") return `${year}-${month}-${day}`;
  return `${day}/${month}/${year}`;
};
const radialPoint = (radius, angle) => {
  const radians = (angle - 90) * Math.PI / 180;
  return { x: 120 + radius * Math.cos(radians), y: 120 + radius * Math.sin(radians) };
};
const radialSlicePath = (startAngle, endAngle) => {
  const outerStart = radialPoint(92, startAngle), outerEnd = radialPoint(92, endAngle);
  const innerEnd = radialPoint(54, endAngle), innerStart = radialPoint(54, startAngle);
  const largeArc = endAngle - startAngle > 180 ? 1 : 0;
  return [
    `M ${outerStart.x} ${outerStart.y}`,
    `A 92 92 0 ${largeArc} 1 ${outerEnd.x} ${outerEnd.y}`,
    `L ${innerEnd.x} ${innerEnd.y}`,
    `A 54 54 0 ${largeArc} 0 ${innerStart.x} ${innerStart.y}`,
    "Z",
  ].join(" ");
};

/* ───────── Python dashboard bridge (no browser/sample fallback) ───────── */
function useDashboard(filters, api) {
  const [tick, setTick] = useState(0);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!api) { setLoading(false); setError("The AnimeVault Python bridge is unavailable."); return; }
    let current = true;
    setLoading(true); setError("");
    api.getDashboard(JSON.stringify(filters), (raw) => {
      if (!current) return;
      try {
        const parsed = JSON.parse(raw);
        if (parsed?.error) throw new Error(parsed.error);
        if (!parsed?.kpis || !Array.isArray(parsed.media) || !parsed?.radial) throw new Error("Dashboard response is incomplete.");
        setData(parsed);
      } catch (e) { setData(null); setError(e.message || "Could not read dashboard data."); }
      finally { setLoading(false); }
    });
    return () => { current = false; };
  }, [api, filters, tick]);

  useEffect(() => {
    if (!api?.dashboardChanged?.connect) return;
    const changed = () => setTick((t) => t + 1);
    api.dashboardChanged.connect(changed);
  }, [api]);
  const refresh = useCallback(() => api ? api.refreshDashboard() : setTick((t) => t + 1), [api]);
  return { data, error, loading, refresh };
}

/* ───────── Building blocks ───────── */
function Glass({ className = "", children, as: Tag = "section", ...rest }) {
  const move = (e) => {
    const r = e.currentTarget.getBoundingClientRect();
    e.currentTarget.style.setProperty("--mx", `${e.clientX - r.left}px`);
    e.currentTarget.style.setProperty("--my", `${e.clientY - r.top}px`);
  };
  return <Tag className={`glass ${className}`} onPointerMove={move} {...rest}>{children}</Tag>;
}

const Panel = ({ title, sub, span = 6, children, t }) => (
  <Glass className={`dv-panel dv-${span}`}>
    <h2>{t(title)}</h2>
    {sub && <p className="dv-sub">{t(sub)}</p>}
    {children}
  </Glass>
);
const Empty = ({ t }) => <p className="dv-empty">{t("Nothing recorded for these filters.")}</p>;

const Select = ({ label, value, onChange, options, t, disabled = false }) => (
  <label className="dv-select">
    <span className="sr">{t(label)}</span>
    <select value={value} onChange={(e) => onChange(e.target.value)} disabled={disabled}>
      {options.map((o) => <option key={o.value} value={o.value}>{t(o.label)}</option>)}
    </select>
  </label>
);

const Kpi = ({ label, value, t }) => (
  <Glass as="div" className="dv-kpi"><span>{t(label)}</span><b>{value}</b></Glass>
);

function RadialExplorer({
  t, radial, dimension, onDimensionChange, onDrill, onBack, onReset,
  ranking, onRankingChange, onViewMatching, queryError, fmt, breadcrumbs,
  canGoBack, onOpenRecord, loading,
}) {
  const dimensions = radial?.dimensions || [];
  const current = dimensions.find((item) => item.key === dimension) || dimensions[0];
  const segments = current?.segments || [];
  const totalMemberships = segments.reduce((sum, item) => sum + item.count, 0);
  const options = dimensions.map((item) => ({ value: item.key, label: item.label }));
  const colors = ["#c4b5fd", "#7fe3cf", "#ffe1a0", "#f5b6d8", "#a9d6ff", "#9be3b0",
    "#ff8f9f", "#a58bf0", "#f7a878", "#82c8e8"];
  let angle = 0;
  const slices = segments.map((segment, index) => {
    const startAngle = angle;
    angle += totalMemberships ? segment.count / totalMemberships * 360 : 0;
    return { ...segment, startAngle, endAngle: angle, color: colors[index % colors.length] };
  });
  const chooseSegment = (segment) => {
    if (!loading) onDrill?.(current, segment);
  };
  const selectByKeyboard = (event, segment) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      chooseSegment(segment);
    }
  };
  const titleEntries = radial?.titles || [];

  return (
    <div className="dv-radial-explorer" aria-describedby="dv-radial-note">
      <div className="dv-radial-controls">
        <Select t={t} label="Breakdown by" value={current?.key || ""}
          onChange={onDimensionChange} options={options} disabled={!options.length || loading} />
        <Select t={t} label="Rank titles by" value={radial?.ranking || ranking}
          onChange={onRankingChange} options={radial?.rankings || []} disabled={loading} />
        <button className="dv-btn" type="button" onClick={onBack} disabled={!canGoBack || loading}>
          ← {t("Back one level")}
        </button>
        <button className="dv-btn" type="button" onClick={onReset} disabled={loading}>{t("Reset exploration")}</button>
      </div>
      <div className="dv-radial-breadcrumbs" aria-label={t("Current exploration path")}>
        <span>{t("Whole library")}</span>
        {breadcrumbs.map((crumb, index) => (
          <span key={`${crumb.dimension}-${index}`} aria-current={index === breadcrumbs.length - 1 ? "location" : undefined}>
            › {t(crumb.dimension)}: {t(crumb.label)}
          </span>
        ))}
      </div>
      {current ? (
        <div className="dv-radial-content">
          <div className="dv-radial-chart">
            <svg viewBox="0 0 240 240" role="group" aria-label={`${t(current.label)} ${t("Distribution chart")}`}>
              <circle cx="120" cy="120" r="92" className="dv-radial-track" />
              {slices.map((segment) => (
                <path key={segment.key} d={radialSlicePath(segment.startAngle, segment.endAngle)}
                  fill={segment.color} className="dv-radial-slice" role="button" tabIndex={loading ? -1 : 0}
                  aria-disabled={loading}
                  aria-label={`${t(segment.label)}: ${fmt(segment.count)} (${segment.percent}%)`}
                  onClick={() => chooseSegment(segment)}
                  onKeyDown={(event) => selectByKeyboard(event, segment)}>
                  <title>{t(segment.label)} · {fmt(segment.count)} · {segment.percent}% {t("of selected records")}</title>
                </path>
              ))}
              <circle cx="120" cy="120" r="52" className="dv-radial-hole" />
              <text x="120" y="115" textAnchor="middle" className="dv-radial-count">{fmt(radial.count)}</text>
              <text x="120" y="137" textAnchor="middle" className="dv-radial-center-label">{t("matching titles")}</text>
            </svg>
            <p className="dv-radial-scope">{fmt(radial.count)} / {fmt(radial.allCount)} {t("titles in this scope")}</p>
          </div>
          <div className="dv-radial-details">
            <ul className="dv-radial-legend">
              {slices.map((segment) => (
                <li key={segment.key}>
                  <i style={{ background: segment.color }} />
                  <button type="button" onClick={() => chooseSegment(segment)} disabled={loading}>
                    <span>{t(segment.label)}</span>
                    <b>{fmt(segment.count)}</b>
                    <small>{segment.percent}%</small>
                  </button>
                </li>
              ))}
            </ul>
            <p id="dv-radial-note" className="dv-radial-note">
              {t(current.overlap
                ? "Segments may overlap; percentages are of the selected records."
                : "Each selected record belongs to one segment.")}
            </p>
          </div>
        </div>
      ) : (
        <p className="dv-empty" role="status">{t("No additional breakdowns are available for this selection.")}</p>
      )}
      <div className="dv-radial-footer">
        <div>
          <h3>{t("Matching titles")}</h3>
          {titleEntries.length ? (
            <ol className="dv-radial-titles">
              {titleEntries.map((item) => (
                <li key={item.id}>
                  <button type="button" onClick={() => onOpenRecord?.(item.id)}>
                    <span>{item.title}</span>
                    <small>{t(item.media)}</small>
                    {item.score != null && <small>{fmt(item.score)} / 10</small>}
                  </button>
                </li>
              ))}
            </ol>
          ) : <p className="dv-empty">{t("No titles match this selection.")}</p>}
        </div>
        <div className="dv-radial-actions">
          <p>{t("Showing")} {fmt(radial.count)} / {fmt(radial.allCount)} {t("titles in this scope")}</p>
          <button className="dv-btn dv-btn--go" type="button" onClick={onViewMatching} disabled={!radial.count || loading}>
            {t("View Matching Titles")}
          </button>
          {queryError && <p className="dv-radial-error" role="alert">{queryError}</p>}
        </div>
      </div>
    </div>
  );
}

/* glossy donut: round-capped bubble segments */
function Donut({ items, center, t, translateLabels = true, onSelect }) {
  const fmt = useFormatNumber();
  const total = items.reduce((s, i) => s + i.count, 0);
  if (!total) return <Empty t={t} />;
  const labelText = (label) => translateLabels ? t(label) : label;
  const R = 70, C = 2 * Math.PI * R, PAD = 12;
  let acc = 0;
  return (
    <div className="dv-donut">
      <svg viewBox="0 0 200 200" role="img" aria-label={t("Distribution chart")}>
        <circle cx="100" cy="100" r={R} className="dv-track" />
        {items.map((it, i) => {
          const len = (C * it.count) / total;
          const el = (
            <circle key={it.label} cx="100" cy="100" r={R} fill="none" stroke={it.color || PAL[i % PAL.length]}
              strokeWidth="24" strokeLinecap="round" transform="rotate(-90 100 100)"
              strokeDasharray={`${Math.max(len - 2 * PAD - 2, 0.01)} ${C}`} strokeDashoffset={-(acc + PAD)}
              role={onSelect ? "button" : undefined} tabIndex={onSelect ? 0 : undefined}
              aria-label={onSelect ? `${labelText(it.label)}: ${fmt(it.count)}` : undefined}
              onClick={() => onSelect?.(it.key)}
              onKeyDown={(event) => {
                if (onSelect && (event.key === "Enter" || event.key === " ")) {
                  event.preventDefault();
                  onSelect(it.key);
                }
              }}>
              <title>{labelText(it.label)}: {fmt(it.count)}</title>
            </circle>
          );
          acc += len;
          return el;
        })}
        <circle cx="100" cy="100" r={R} fill="none" stroke="url(#dv-ring)" strokeWidth="24" pointerEvents="none" />
        <text x="100" y="108" textAnchor="middle" className="dv-donut-n">{center}</text>
      </svg>
      <ul className="dv-legend">
        {items.map((it, i) => (
          <li key={it.label}>
            <i style={{ background: it.color || PAL[i % PAL.length] }} />
            {onSelect ? (
              <button type="button" className="dv-legend__select" onClick={() => onSelect(it.key)}>
                {labelText(it.label)} <b>{fmt(it.count)}</b> <small>({Math.round((it.count / total) * 100)}%)</small>
              </button>
            ) : <>{labelText(it.label)} <b>{fmt(it.count)}</b> <small>({Math.round((it.count / total) * 100)}%)</small></>}
          </li>
        ))}
      </ul>
    </div>
  );
}

function HBars({ items, label = (i) => i.label, t, translateLabels = true, onSelect }) {
  const fmt = useFormatNumber();
  if (!items.length) return <Empty t={t} />;
  const labelText = (item) => translateLabels ? t(label(item)) : label(item);
  const max = Math.max(...items.map((i) => i.count), 1);
  return (
    <ul className="dv-hbars">
      {items.map((it, i) => (
        <li key={label(it)}>
          {onSelect ? <button type="button" className="dv-bar-select" onClick={() => onSelect(it.value ?? it.label)}>{labelText(it)}</button> : <span>{labelText(it)}</span>}
          <span className="dv-tube" style={{ "--c": PAL[i % PAL.length] }}><i style={{ width: `${(it.count / max) * 100}%` }} /></span>
          <b>{fmt(it.count)}</b>
        </li>
      ))}
    </ul>
  );
}

function Funnel({ items, t, onSelect }) {
  const fmt = useFormatNumber();
  const max = Math.max(...items.map((i) => i.count), 1);
  return (
    <ul className="dv-funnel">
      {items.map((it) => (
        <li key={it.key}>
          {onSelect ? <button type="button" className="dv-bar-select" onClick={() => onSelect(it.key)}>{t(it.label)}</button> : <span>{t(it.label)}</span>}
          <div><i style={{ width: `${Math.max((it.count / max) * 100, 4)}%`, "--c": STATUS_C[it.key] }} /></div>
          <b>{fmt(it.count)}</b>
        </li>
      ))}
    </ul>
  );
}

function StatusByMedia({ data, statuses, t }) {
  const fmt = useFormatNumber();
  const statusLabel = (key, media) => {
    if (key === "active") return media === "anime" ? t("Watching") : t("Reading");
    if (key === "planned") return media === "anime" ? t("Plan to Watch") : t("Plan to Read");
    return t(statuses.find((status) => status.key === key)?.label || key);
  };
  const rows = Object.entries(data).map(([m, s]) => [m, s, Object.values(s).reduce((a, b) => a + b, 0)]).filter((r) => r[2]);
  if (!rows.length) return <Empty t={t} />;
  return (
    <>
      <ul className="dv-hbars">
        {rows.map(([m, s, n]) => (
          <li key={m}>
            <span>{t(m[0].toUpperCase() + m.slice(1))}</span>
            <span className="dv-tube dv-stack">
              {statuses.map((k) => s[k.key] > 0 && (
                <i key={k.key} title={`${statusLabel(k.key, m)}: ${fmt(s[k.key])}`} style={{ flexGrow: s[k.key], "--c": STATUS_C[k.key] }} />
              ))}
            </span>
            <b>{fmt(n)}</b>
          </li>
        ))}
      </ul>
      <ul className="dv-legend dv-legend--row">
        {statuses.map((k) => <li key={k.key}><i style={{ background: STATUS_C[k.key] }} />{t(k.label)}</li>)}
      </ul>
    </>
  );
}

function Line({ points, t }) {
  const fmt = useFormatNumber();
  const locale = useContext(LocaleContext);
  if (!points.length) return <Empty t={t} />;
  const categories = ["anime", "manga", "manhwa", "manhua"];
  const W = 700, H = 190, P = 42;
  const max = Math.max(...points.map((point) => categories.reduce((sum, media) => sum + point[media], 0)), 1);
  const x = (i) => (points.length === 1 ? W / 2 : P + (i * (W - 2 * P)) / (points.length - 1));
  const y = (v) => H - P - (v / max) * (H - 2 * P);
  const step = Math.ceil(points.length / 6);
  return (
    <>
    <svg viewBox={`0 0 ${W} ${H + 28}`} className="dv-line-svg" role="img" aria-label={t("Recorded dates by month")}>
      {[0, 0.5, 1].map((fraction) => {
        const value = Math.round(max * fraction);
        const yPos = y(value);
        return <g key={fraction}><line x1={P} x2={W - P} y1={yPos} y2={yPos} className="dv-grid-line" />
          <text x={P - 6} y={yPos + 4} textAnchor="end">{fmt(value)}</text></g>;
      })}
      {categories.map((media) => {
        const path = points.map((point, index) =>
          `${index ? "L" : "M"}${x(index)} ${y(point[media])}`,
        ).join(" ");
        return <path key={media} d={path} className="dv-line" style={{ stroke: MEDIA_C[media] }} />;
      })}
      {points.map((p, i) => (
        <g key={p.ym}>
          {categories.map((media) => <circle key={media} cx={x(i)} cy={y(p[media])} r="4" fill={MEDIA_C[media]}>
            <title>{monthLabel(p.ym, locale)} · {t(media)}: {fmt(p[media])}</title>
          </circle>)}
          {(i % step === 0 || i === points.length - 1) && <text x={x(i)} y={H + 16} textAnchor="middle">{monthLabel(p.ym, locale)}</text>}
        </g>
      ))}
    </svg>
    <ul className="dv-legend dv-legend--row">
      {categories.map((media) => <li key={media}><i style={{ background: MEDIA_C[media] }} />{t(media)}</li>)}
    </ul>
    </>
  );
}

function Heat({ heat, t }) {
  const fmt = useFormatNumber();
  const locale = useContext(LocaleContext);
  const years = Object.keys(heat).sort();
  if (!years.length) return <Empty t={t} />;
  const max = Math.max(1, ...years.flatMap((y) => Object.values(heat[y])));
  const monthNames = Array.from({ length: 12 }, (_, month) =>
    new Intl.DateTimeFormat(locale, { month: "short" }).format(new Date(2020, month, 1)),
  );
  return (
    <div className="dv-heat">
      <div className="dv-heat-months"><span />{monthNames.map((name, month) => <span key={month}>{name}</span>)}</div>
      {years.map((y) => (
        <div key={y}>
          <span>{y}</span>
          {Array.from({ length: 12 }, (_, m) => {
            const c = heat[y][m + 1] || 0;
            const label = monthLabel(`${y}-${String(m + 1).padStart(2, "0")}`, locale);
            return <i key={m} className={c === 0 ? "is-zero" : ""} title={`${label}: ${fmt(c)}`}
              style={{ "--k": c / max }} aria-label={`${label}: ${fmt(c)}`}>{m + 1}</i>;
          })}
        </div>
      ))}
      <div className="dv-heat-legend"><span>{t("Less activity")}</span>
        {[0, 0.25, 0.5, 0.75, 1].map((level) => <i key={level} className={level === 0 ? "is-zero" : ""}
          style={{ "--k": level }} title={`${fmt(Math.round(level * max))} ${t("recorded events")}`} />)}
        <span>{t("More activity")}</span>
      </div>
    </div>
  );
}

function Columns({ items, t }) {
  const fmt = useFormatNumber();
  const locale = useContext(LocaleContext);
  if (!items.length) return <Empty t={t} />;
  const max = Math.max(...items.map((i) => i.count), 1);
  const step = Math.ceil(items.length / 10);
  return (
    <div className="dv-cols">
      {items.map((it, i) => (
        <div key={it.ym || it.year} title={`${it.ym ? monthLabel(it.ym, locale) : it.year}: ${fmt(it.count)}`}>
          <i style={{ height: `${Math.max((it.count / max) * 100, 3)}%` }} />
          <span>{i % step === 0 ? (it.ym ? monthLabel(it.ym, locale) : it.year) : ""}</span>
        </div>
      ))}
    </div>
  );
}

/* the memorable bit: genres as floating glass bubbles, packed on a spiral */
function Bubbles({ items, t }) {
  const fmt = useFormatNumber();
  const { nodes, box } = useMemo(() => {
    const max = Math.max(...items.map((i) => i.count), 1);
    const placed = [];
    items.forEach((it) => {
      const r = 18 + 46 * Math.sqrt(it.count / max);
      for (let t = 0; t < 6000; t++) {
        const a = t * 2.39996, d = 2.4 * Math.sqrt(t);
        const x = Math.cos(a) * d * 1.5, y = Math.sin(a) * d;
        if (placed.every((p) => Math.hypot(p.x - x, p.y - y) >= p.r + r + 4)) { placed.push({ ...it, x, y, r }); return; }
      }
    });
    if (!placed.length) return { nodes: [], box: [0, 0, 10, 10] };
    const x0 = Math.min(...placed.map((p) => p.x - p.r)) - 8, x1 = Math.max(...placed.map((p) => p.x + p.r)) + 8;
    const y0 = Math.min(...placed.map((p) => p.y - p.r)) - 8, y1 = Math.max(...placed.map((p) => p.y + p.r)) + 8;
    return { nodes: placed, box: [x0, y0, x1 - x0, y1 - y0] };
  }, [items]);
  if (!nodes.length) return <Empty t={t} />;
  return (
    <>
      <svg viewBox={box.join(" ")} className="dv-bubbles" role="img" aria-label={t("Genre bubble map")}>
        {nodes.map((p, i) => {
          const c = MEDIA_C[p.media] || PAL[i % PAL.length], fs = Math.min(14, p.r / 2.4);
          const n = Math.max(3, Math.floor(p.r / 4));
          return (
            <g key={p.label} className="dv-bubble" style={{ animationDelay: `${(i % 7) * -0.9}s` }}>
              <circle cx={p.x} cy={p.y} r={p.r} fill={c} fillOpacity=".34" stroke="rgba(255,255,255,.55)" strokeWidth="1.2" />
              <circle cx={p.x} cy={p.y} r={p.r} fill="url(#dv-sphere)" />
              <ellipse cx={p.x - p.r * 0.34} cy={p.y - p.r * 0.5} rx={p.r * 0.36} ry={p.r * 0.16} fill="#fff" opacity=".6"
                transform={`rotate(-28 ${p.x - p.r * 0.34} ${p.y - p.r * 0.5})`} />
              <text x={p.x} y={p.y + fs * 0.1} textAnchor="middle" fontSize={fs}>{p.label.length > n ? p.label.slice(0, n - 1) + "…" : p.label}</text>
              <text x={p.x} y={p.y + fs * 1.25} textAnchor="middle" fontSize={fs * 0.82} className="dv-bn">{fmt(p.count)}</text>
              <title>{p.label}: {fmt(p.count)}</title>
            </g>
          );
        })}
      </svg>
      <ul className="dv-legend dv-legend--row">
        {Object.entries(MEDIA_C).map(([m, c]) => <li key={m}><i style={{ background: c }} />{t(m[0].toUpperCase() + m.slice(1))}</li>)}
      </ul>
    </>
  );
}

function MetadataTable({ data, t }) {
  const media = ["anime", "manga", "manhwa", "manhua"];
  const fields = [
    ["poster", "Missing posters"],
    ["description", "Missing descriptions"],
    ["genres", "Missing genres"],
    ["releaseDate", "Missing release dates"],
    ["progressTotal", "Missing episode/chapter totals"],
  ];
  return (
    <div className="dv-table-wrap">
      <table className="dv-table">
        <thead><tr><th>{t("Metadata field")}</th>{media.map((key) => <th key={key}>{t(key)}</th>)}<th>{t("Missing")}</th></tr></thead>
        <tbody>{fields.map(([key, label]) => (
          <tr key={key}><th scope="row">{t(label)}</th>
            {media.map((category) => <td key={category}>{data[key]?.byMedia?.[category] ?? 0}</td>)}
            <td>{data[key]?.missing ?? 0}</td>
          </tr>
        ))}</tbody>
      </table>
      <p className="dv-sub">{t("Unknown categories are reported in totals but not split into the four supported media columns.")}</p>
    </div>
  );
}

function ReleaseYears({ items, t }) {
  const fmt = useFormatNumber();
  if (!items.length) return <Empty t={t} />;
  const grouped = items.reduce((result, item) => {
    result[item.year] ||= {};
    result[item.year][item.media] = item.count;
    return result;
  }, {});
  const years = Object.keys(grouped).sort();
  const media = ["anime", "manga", "manhwa", "manhua"];
  const maximum = Math.max(...items.map((item) => item.count), 1);
  return (
    <div className="dv-release-years">
      {years.map((year) => <div key={year} className="dv-release-row">
        <span>{year}</span><div className="dv-release-bars">
          {media.map((category) => {
            const count = grouped[year][category] || 0;
            return count > 0 && <i key={category} title={`${t(category)} · ${year}: ${fmt(count)}`}
              style={{ width: `${Math.max(4, count / maximum * 100)}%`, "--c": MEDIA_C[category] }} />;
          })}
        </div><b>{fmt(Object.values(grouped[year]).reduce((sum, count) => sum + count, 0))}</b>
      </div>)}
      <ul className="dv-legend dv-legend--row">{media.map((category) =>
        <li key={category}><i style={{ background: MEDIA_C[category] }} />{t(category)}</li>)}</ul>
    </div>
  );
}

/* ───────── Page ───────── */
export default function Dashboard({
  api, onBack, onRecommendations, onOpenRecord, t = (text) => text,
  dateFormat = "DD/MM/YYYY", locale = "en",
}) {
  const [f, setF] = useState(ALL);
  const [radialDimension, setRadialDimension] = useState("");
  const [radialTrail, setRadialTrail] = useState([]);
  const [ranking, setRanking] = useState("title_asc");
  const [queryError, setQueryError] = useState("");
  const dashboardFilters = useMemo(() => ({ ...f, ranking }), [f, ranking]);
  const { data, error, loading, refresh } = useDashboard(dashboardFilters, api);
  useEffect(() => {
    const available = data?.radial?.dimensions || [];
    if (!available.some((item) => item.key === radialDimension)) {
      setRadialDimension(available[0]?.key || "");
    }
  }, [data, radialDimension]);
  const fmt = (value) => (value ?? 0).toLocaleString(locale);
  if (loading && !data) return <div className="dv-page" role="status">{t("Loading dashboard from the AnimeVault database…")}</div>;
  if (error && !data) return <div className="dv-page" role="alert"><h1>{t("Dashboard unavailable")}</h1><p>{error}</p><button className="dv-btn" onClick={refresh}>{t("Retry")}</button></div>;
  if (!data) return <div className="dv-page" role="alert"><h1>{t("Dashboard unavailable")}</h1><button className="dv-btn" onClick={refresh}>{t("Retry")}</button></div>;
  const k = data.kpis, o = data.options || {};
  const activity = data.personalActivity || {};
  const radial = data.radial || { dimensions: [], titles: [], count: 0, allCount: data.allCount || 0 };
  const dimensions = radial.dimensions || [];
  const currentDimension = dimensions.find((item) => item.key === radialDimension) || dimensions[0];
  const set = (key) => (v) => {
    setRadialTrail([]);
    setRadialDimension("");
    setF((previous) => ({ ...previous, [key]: v }));
  };
  const withAll = (label, list = []) => [{ value: "all", label }, ...list];
  const call = (fn, name, ...a) => (fn ? fn(...a) : window.dashboard?.[name]?.(...a));
  const resetFilters = () => {
    setF(ALL);
    setRadialTrail([]);
    setRadialDimension("");
    setRanking("title_asc");
    setQueryError("");
  };
  const filterActive = Object.keys(ALL).some((key) => f[key] !== ALL[key]);
  const drillRadial = (dimension, segment) => {
    const filterKey = dimension.key === "activity" ? "activity_event" : dimension.key;
    setRadialTrail((previous) => [
      ...previous,
      {
        filters: f,
        dimensionKey: dimension.key,
        dimension: dimension.label,
        label: segment.label,
      },
    ]);
    setF((previous) => ({ ...previous, [filterKey]: segment.value }));
    setRadialDimension("");
  };
  const stepBackRadial = () => {
    if (!radialTrail.length) return;
    const previous = radialTrail[radialTrail.length - 1];
    setRadialTrail((trail) => trail.slice(0, -1));
    setF(previous.filters);
    setRadialDimension(previous.dimensionKey);
    setQueryError("");
  };
  const viewMatchingTitles = () => {
    setQueryError("");
    if (!api?.applyDashboardFilters) {
      setQueryError(t("The library query bridge is unavailable."));
      return;
    }
    try {
      api.applyDashboardFilters(JSON.stringify({ filters: f, ranking }), (raw) => {
        try {
          const result = JSON.parse(raw);
          if (!result?.ok) throw new Error(result?.error || t("Could not apply this query to the library."));
          call(onBack, "goBack");
        } catch (requestError) {
          setQueryError(requestError.message || t("Could not apply this query to the library."));
        }
      });
    } catch (requestError) {
      setQueryError(requestError.message || t("Could not apply this query to the library."));
    }
  };
  return (
    <LocaleContext.Provider value={locale}>
    <div className="dv-page" lang={locale} dir={locale === "ar" || locale === "ur" ? "rtl" : "ltr"}>
      <svg width="0" height="0" style={{ position: "absolute" }} aria-hidden="true">
        <defs>
          <linearGradient id="dv-ring" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#fff" stopOpacity=".7" /><stop offset=".5" stopColor="#fff" stopOpacity="0" />
            <stop offset="1" stopColor="#fff" stopOpacity=".18" />
          </linearGradient>
          <radialGradient id="dv-gloss" cx=".32" cy=".28" r=".6">
            <stop offset="0" stopColor="#fff" stopOpacity=".9" /><stop offset=".6" stopColor="#fff" stopOpacity="0" />
          </radialGradient>
          <radialGradient id="dv-sphere" cx=".5" cy=".5" r=".5">
            <stop offset=".6" stopColor="#fff" stopOpacity="0" /><stop offset="1" stopColor="#fff" stopOpacity=".3" />
          </radialGradient>
          <linearGradient id="dv-area" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#7fe3cf" stopOpacity=".35" /><stop offset="1" stopColor="#7fe3cf" stopOpacity="0" />
          </linearGradient>
        </defs>
      </svg>

      <header className="dv-head">
        <div>
          <h1>{t("Library Dashboard")}</h1>
          <p className="dv-sub">{t("Collection metrics and recorded progress activity")}</p>
        </div>
        <div className="dv-actions">
          <span className="dv-sub">{t("Updated")} {new Date(data.updatedAt).toLocaleTimeString(locale)}</span>
          <button className="dv-btn" onClick={() => call(onBack, "goBack")}>← {t("Back to Library")}</button>
          <button className="dv-btn dv-btn--go" onClick={refresh}>{t("Refresh")}</button>
        </div>
      </header>

      {data.error && <p role="alert">{data.error} <button className="dv-btn" onClick={refresh}>{t("Retry")}</button></p>}
      {k.total === 0 && <p className="dv-empty" role="status">{t("Your library is empty for the selected filters.")}</p>}

      <h2 className="dv-section-title">{t("Whole library")}</h2>
      <div className="dv-kpis">
        <Kpi t={t} label="Total items" value={fmt(k.total)} />
        {["anime", "manga", "manhwa", "manhua"].map((media) =>
          <Kpi key={media} t={t} label={media} value={fmt(k.categoryTotals?.[media] || 0)} />)}
        {data.media.some((item) => item.key === "unknown") &&
          <Kpi t={t} label="Unknown media" value={fmt(data.media.find((item) => item.key === "unknown")?.count || 0)} />}
        <Kpi t={t} label="Completed items" value={fmt(k.completed)} />
        <Kpi t={t} label="In progress" value={fmt(k.inProgress)} />
        <Kpi t={t} label="Favorites" value={fmt(k.favorites)} />
        {k.avgScore != null && <Kpi t={t} label="Avg Anime score" value={`${k.avgScore} / 10`} />}
        {k.avgScore != null && <Kpi t={t} label="Rated Anime" value={fmt(k.ratedCount)} />}
        <Kpi t={t} label="Episodes" value={`${fmt(k.episodes[0])} / ${fmt(k.episodes[1])}`} />
        <Kpi t={t} label="Chapters" value={`${fmt(k.chapters[0])} / ${fmt(k.chapters[1])}`} />
        <Kpi t={t} label="Average progress" value={k.progressPercent == null ? "—" : `${fmt(k.progressPercent)}%`} />
        <Kpi t={t} label="Tiered items" value={fmt(k.tiered)} />
        <Kpi t={t} label="Unique genres" value={fmt(k.uniqueGenres)} />
      </div>

      <Glass className="dv-filters">
        <Select t={t} label="Year" value={f.year} onChange={set("year")} options={withAll("All years", o.year)} />
        <Select t={t} label="Media" value={f.media} onChange={set("media")} options={withAll("All media", o.media)} />
        <Select t={t} label="Status" value={f.status} onChange={set("status")} options={withAll("All statuses", o.status)} />
        <Select t={t} label="Format" value={f.format} onChange={set("format")} options={withAll("All formats", o.format)} />
        <Select t={t} label="Genre" value={f.genre} onChange={set("genre")} options={withAll("All genres", o.genre)} />
        <Select t={t} label="Recorded dates" value={f.dates} onChange={set("dates")} options={DATES} />
        <Select t={t} label="Activity type" value={f.activity_type} onChange={set("activity_type")} options={ACTIVITY_TYPES} />
        <button className="dv-btn" type="button" onClick={resetFilters} disabled={!filterActive}>{t("Reset filters")}</button>
      </Glass>
      <p className="dv-filter-note">{t("Media, status, format and genre filters apply to both sections. Recorded-date filters affect personal activity only.")}</p>
      {loading && <p className="dv-loading" role="status">{t("Updating dashboard…")}</p>}

      <Panel t={t} title="Radial collection explorer"
        sub="Explore the saved collection through data-backed, drillable breakdowns." span={12}>
        <RadialExplorer
          t={t}
          radial={radial}
          dimension={currentDimension?.key || ""}
          onDimensionChange={setRadialDimension}
          onDrill={drillRadial}
          onBack={stepBackRadial}
          onReset={resetFilters}
          ranking={ranking}
          onRankingChange={setRanking}
          onViewMatching={viewMatchingTitles}
          queryError={queryError}
          fmt={fmt}
          breadcrumbs={radialTrail}
          canGoBack={radialTrail.length > 0}
          onOpenRecord={(id) => call(onOpenRecord, "openRecord", id)}
          loading={loading}
        />
      </Panel>

      <div className="dv-grid">
        <Panel t={t} title="Media distribution" sub="Share of the selected collection by media category." span={6}>
          <Donut t={t} center={fmt(k.total)} items={data.media.map((m) => ({ ...m, color: MEDIA_C[m.key] }))}
            onSelect={(value) => value && set("media")(value)} />
        </Panel>
        <Panel t={t} title="Format proportions" sub="Format mix from saved anime media types and literature formats." span={6}>
          <Donut t={t} translateLabels={false} center={data.formats.length} items={data.formats}
            onSelect={(value) => value && set("format")(value)} />
        </Panel>

        <Panel t={t} title="Genre bubble map" sub="Bubble size is the number of matching records; colour is the media type most often tagged." span={7}>
          <Bubbles t={t} items={data.genres} />
        </Panel>
        <Panel t={t} title="Status breakdown" sub="Statuses are independent states, not sequential stages." span={5}>
          <Funnel t={t} items={data.status} onSelect={(value) => set("status")(value)} />
        </Panel>

        <Panel t={t} title="Most common genres" sub="Distinct genre tags on matching library records." span={6}>
          <HBars t={t} translateLabels={false} items={data.genrePercentages.slice(0, 8)}
            onSelect={(value) => set("genre")(value)} />
        </Panel>
        <Panel t={t} title="Status by media type" sub="Each bar splits one media category by status." span={6}>
          <StatusByMedia t={t} data={data.statusByMedia} statuses={data.status} />
        </Panel>

        <Panel t={t} title="Tier distribution" sub="Saved personal tiers; unranked items are not counted." span={6}>
          <HBars t={t} items={data.tiers} label={(i) => i.tier} />
        </Panel>
        <Panel t={t} title="Release years" sub="Anime season year, aired date and literature start dates when available." span={6}>
          <ReleaseYears t={t} items={data.releaseYears} />
        </Panel>
        <Panel t={t} title="Rating distribution" sub="Only saved non-zero anime ratings are included." span={6}>
          <HBars t={t} translateLabels={false} items={data.ratingDistribution}
            label={(item) => `${item.score} / 10`} />
        </Panel>
        <Panel t={t} title="Favorite titles" sub="Saved favorites in the current library selection; showing up to eight." span={6}>
          {data.favoriteTitles.length ? <ul className="dv-rows dv-favorites">
            {data.favoriteTitles.map((item) => <li key={item.id}>
              <button onClick={() => call(onOpenRecord, "openRecord", item.id)}>
                <span className="dv-rt">{item.title}</span><small>{t(item.media)}</small>
              </button>
            </li>)}
          </ul> : <Empty t={t} />}
        </Panel>
        <Panel t={t} title="Metadata completeness" sub="Missing fields remain distinct from zero-valued progress." span={6}>
          <MetadataTable t={t} data={data.metadataCompleteness} />
        </Panel>
      </div>

      <h2 className="dv-section-title">{t("Personal activity")}</h2>
      <div className="dv-kpis">
        <Kpi t={t} label="Recorded items" value={fmt(activity.recordedItems)} />
        <Kpi t={t} label="Recorded events" value={fmt(activity.recordedEvents)} />
        <Kpi t={t} label="Titles started" value={fmt(activity.startedTitles)} />
        <Kpi t={t} label="Titles completed" value={fmt(activity.completedTitles)} />
        <Kpi t={t} label="Start dates" value={fmt(activity.starts)} />
        <Kpi t={t} label="Last progress dates" value={fmt(activity.lastProgressDates)} />
        <Kpi t={t} label="Completion dates" value={fmt(activity.completionDates)} />
        <Kpi t={t} label="Currently watching" value={fmt(activity.currentlyWatching)} />
        <Kpi t={t} label="Currently reading" value={fmt(activity.currentlyReading)} />
        <Kpi t={t} label="Episodes watched" value={fmt(activity.episodesWatched)} />
        <Kpi t={t} label="Chapters read" value={fmt(activity.chaptersRead)} />
      </div>
      <div className="dv-grid">
        <Panel t={t} title="Recorded personal dates by month" sub="Uses saved first/last progress and completion dates; no history is inferred." span={6}>
          <Line t={t} points={data.monthsByMedia} />
        </Panel>
        <Panel t={t} title="Recorded-date heat map" sub="Saved personal progress dates grouped by year and month." span={6}>
          <Heat t={t} heat={data.heat} />
        </Panel>
        <Panel t={t} title="Personal activity by media" sub="Counts recorded personal dates by Anime, Manga, Manhwa and Manhua." span={6}>
          <Donut t={t} center={fmt(activity.recordedEvents)}
            items={data.activityByMedia.map((item) => ({ ...item, color: MEDIA_C[item.key] }))} />
        </Panel>
        <Panel t={t} title="Completion trends" sub="Only persisted completion dates are included." span={6}>
          <Columns t={t} items={data.completionTrends} />
        </Panel>

        <Panel t={t} title="In progress" span={6}>
          {data.inProgress.length ? (
            <ul className="dv-rows">
              {data.inProgress.map((r) => (
                <li key={r.id}>
                  <button onClick={() => call(onOpenRecord, "openRecord", r.id)}>
                    <span className="dv-rt">{r.title}</span>
                    <small>{t(r.media)}</small>
                    <span className="dv-tube dv-mini" style={{ "--c": MEDIA_C[r.media] }}>
                      <i style={{ width: `${r.total ? Math.min(100, (r.progress / r.total) * 100) : 0}%` }} />
                    </span>
                    <b>{r.progress}/{r.total || "?"}</b>
                  </button>
                </li>
              ))}
            </ul>
          ) : <Empty t={t} />}
        </Panel>
        <Panel t={t} title="Recent recorded activity" span={6}>
          {data.activity.length ? (
            <ul className="dv-rows dv-act">
              {data.activity.map((a) => (
                <li key={`${a.id}:${a.type}:${a.date}`}>
                  <small>{formatDate(a.date, dateFormat)}</small>
                  <span>{t(a.label)} · {t(a.media)}</span>
                  <button type="button" className="dv-activity-link" onClick={() => call(onOpenRecord, "openRecord", a.id)}>{a.title}</button>
                </li>
              ))}
            </ul>
          ) : <Empty t={t} />}
        </Panel>
      </div>

      <div className="dv-grid">
        <Panel t={t} title="Recommendations" sub="Generated by the existing recommendation workflow." span={12}>
          <button className="dv-btn dv-btn--wide" onClick={() => call(onRecommendations, "openRecommendations")}>{t("Open Recommendations")}</button>
        </Panel>
      </div>
    </div>
    </LocaleContext.Provider>
  );
}
