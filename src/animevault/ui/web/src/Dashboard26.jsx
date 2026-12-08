import { Fragment, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import ChartJS from "chart.js/auto";
import "./dashboard26.css";

const MEDIA_ORDER = ["anime", "manga", "manhwa", "manhua"];
const MEDIA_COLORS = { anime: "#8b5cf6", manga: "#06b6d4", manhwa: "#f59e0b", manhua: "#10b981" };
const STATUS_COLORS = {
  planned: "#8b5cf6", hold: "#f59e0b", done: "#10b981", dropped: "#f43f5e", active: "#06b6d4", unknown: "#64748b",
};
const TIER_COLORS = {
  SSS: "#f43f5e", SS: "#f59e0b", S: "#eab308", A: "#10b981", B: "#06b6d4",
  C: "#3b82f6", D: "#8b5cf6", E: "#64748b", F: "#475569",
};
const TIER_ORDER = ["SSS", "SS", "S", "A", "B", "C", "D", "E", "F"];
const STATUS_ORDER = ["planned", "hold", "done", "dropped", "active"];
const STATUS_LABELS = {
  planned: "Plan to Watch", hold: "On Hold", done: "Completed", dropped: "Dropped",
  active: "Watching", unknown: "Unknown",
};
const DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const SEASON_COLORS = ["#38bdf8", "#34d399", "#fbbf24", "#f472b6"];
const ALL_FILTERS = {
  media: "all", status: "all", format: "all", genre: "all", dates: "all", year: "all",
  activity_type: "all", tier: "all", rating: "all", completion: "all", favorite: "all",
  studio: "all", author: "all", artist: "all", activity_event: "all", query: "", ranking: "title_asc",
};

const readPalette = (variant) => {
  const rootStyle = getComputedStyle(document.documentElement);
  const appStyle = getComputedStyle(document.querySelector(".av-app") || document.documentElement);
  const read = (name, fallback) => appStyle.getPropertyValue(name).trim() || rootStyle.getPropertyValue(name).trim() || fallback;
  const accent = read("--av-accent", variant === "gacha" ? "#ff7ad9" : "#8b5cf6");
  const secondary = read("--av-secondary", variant === "gacha" ? "#7dffcf" : "#06b6d4");
  const bg = read("--av-bg", variant === "gacha" ? "#0b0714" : "#090b10");
  const surface = read("--av-surface", variant === "gacha" ? "#170d26" : "#111622");
  const text = read("--av-text", "#e2e8f0");
  const series = variant === "gacha"
    ? [TIER_COLORS.SSS, TIER_COLORS.SS, TIER_COLORS.S, TIER_COLORS.A, TIER_COLORS.B,
      TIER_COLORS.C, TIER_COLORS.D, "#f472b6", "#38bdf8", "#a78bfa"]
    : [accent, secondary, "#10b981", "#f59e0b", "#f43f5e", "#ec4899", "#3b82f6", "#14b8a6", "#eab308", "#a855f7"];
  const grid = variant === "gacha" ? "rgba(255, 255, 255, 0.14)" : "rgba(148, 163, 184, 0.16)";
  const muted = variant === "gacha" ? "rgba(247, 236, 255, 0.68)" : "rgba(226, 232, 240, 0.66)";
  return { accent, secondary, bg, surface, text, series, grid, muted, variant };
};

const usePalette = (variant) => {
  const [palette, setPalette] = useState(() => readPalette(variant));
  useEffect(() => {
    const update = () => setPalette(readPalette(variant));
    update();
    const observer = new MutationObserver(update);
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ["class", "style", "data-theme"] });
    observer.observe(document.body, { attributes: true, attributeFilter: ["class", "style", "data-theme"] });
    return () => observer.disconnect();
  }, [variant]);
  return palette;
};

const fmt = (value, digits = 0) => new Intl.NumberFormat(undefined, {
  minimumFractionDigits: 0,
  maximumFractionDigits: digits,
}).format(Number(value) || 0);

const formatDate = (value, format = "DD/MM/YYYY") => {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(value || ""));
  if (!match) return String(value || "");
  const [, year, month, day] = match;
  if (format === "MM/DD/YYYY") return `${month}/${day}/${year}`;
  if (format === "YYYY-MM-DD") return `${year}-${month}-${day}`;
  return `${day}/${month}/${year}`;
};

const shortDate = (value) => {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(value || ""));
  if (!match) return String(value || "");
  const [, year, month, day] = match;
  return `${day}/${month}/${year}`;
};

const withAll = (label, options) => [{ value: "all", label }, ...(options || [])];

const useReducedMotion = () => {
  const [reduced, setReduced] = useState(() => (
    typeof window !== "undefined" && window.matchMedia
      ? window.matchMedia("(prefers-reduced-motion: reduce)").matches
      : false
  ));

  useEffect(() => {
    if (typeof window === "undefined" || !window.matchMedia) return undefined;
    const query = window.matchMedia("(prefers-reduced-motion: reduce)");
    const update = () => setReduced(query.matches);
    update();
    query.addEventListener?.("change", update);
    return () => query.removeEventListener?.("change", update);
  }, []);

  return reduced;
};

const useInView = ({ threshold = 0.08, rootMargin = "0px 0px -8% 0px", once = true } = {}) => {
  const ref = useRef(null);
  const [inView, setInView] = useState(false);

  useEffect(() => {
    const element = ref.current;
    if (!element) return undefined;
    if (typeof IntersectionObserver === "undefined") {
      setInView(true);
      return undefined;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        const entry = entries[0];
        if (!entry) return;
        if (entry.isIntersecting) {
          setInView(true);
          if (once) observer.disconnect();
        }
      },
      { threshold, rootMargin },
    );
    observer.observe(element);
    return () => observer.disconnect();
  }, [threshold, rootMargin, once]);

  useLayoutEffect(() => {
    const element = ref.current;
    if (!element || typeof IntersectionObserver === "undefined") return;
    const rect = element.getBoundingClientRect();
    if (rect.top < window.innerHeight && rect.bottom > 0) setInView(true);
  }, []);

  return [ref, inView];
};

const Bar = ({ width, background, className = "", style = {}, title }) => {
  const [mounted, setMounted] = useState(false);
  useEffect(() => {
    const id = requestAnimationFrame(() => setMounted(true));
    return () => cancelAnimationFrame(id);
  }, []);
  return (
    <i
      className={className}
      title={title}
      style={{
        width: mounted ? width : 0,
        background,
        transition: "width 700ms cubic-bezier(0.22, 1, 0.36, 1)",
        ...style,
      }}
    />
  );
};

const chartBase = (palette, extra = {}) => ({
  responsive: true,
  maintainAspectRatio: false,
  animation: { duration: 450 },
  interaction: { mode: "index", intersect: false },
  plugins: {
    legend: { display: false, labels: { color: palette.text, font: { size: 11 } } },
    tooltip: {
      backgroundColor: "rgba(9, 11, 16, 0.96)",
      borderColor: palette.accent,
      borderWidth: 1,
      titleColor: palette.text,
      bodyColor: palette.text,
      padding: 10,
            cornerRadius: 8,
            animation: { duration: 150 },
    },
  },
  scales: {
    x: { grid: { color: palette.grid }, ticks: { color: palette.muted || palette.text, font: { size: 10 } } },
    y: { beginAtZero: true, grid: { color: palette.grid }, ticks: { color: palette.muted || palette.text, font: { size: 10 } } },
  },
  ...extra,
});

function Chart({ type, data, options, height = 240, className = "", animateOnUpdate = false }) {
  const canvasRef = useRef(null);
  const chartRef = useRef(null);
  const animateRef = useRef(animateOnUpdate);
  animateRef.current = animateOnUpdate;
  const dataJson = JSON.stringify(data || {});
  const optionsJson = JSON.stringify(options || {});
  const firstUpdateRef = useRef(true);
  // The chart is created once; the effect below handles data changes.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!canvasRef.current) return undefined;
    chartRef.current = new ChartJS(canvasRef.current, {
      type,
      data: data || {},
      options: { responsive: true, maintainAspectRatio: false, animation: { duration: 450 }, ...(options || {}) },
    });
    return () => {
      chartRef.current?.destroy();
      chartRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (!chartRef.current) {
      chartRef.current = new ChartJS(canvasRef.current, {
        type,
        data: data || {},
        options: { responsive: true, maintainAspectRatio: false, animation: { duration: 450 }, ...(options || {}) },
      });
      firstUpdateRef.current = false;
      return;
    }
    if (firstUpdateRef.current) {
      firstUpdateRef.current = false;
      return;
    }
    const chart = chartRef.current;
    if (chart.config.type !== type) {
      chart.destroy();
      chartRef.current = new ChartJS(canvasRef.current, {
        type,
        data: data || {},
        options: { responsive: true, maintainAspectRatio: false, animation: { duration: 450 }, ...(options || {}) },
      });
      return;
    }
    chart.data = data || {};
    chart.options = { responsive: true, maintainAspectRatio: false, animation: { duration: 450 }, ...(options || {}) };
    // Filter changes update the existing chart without replaying its entrance.
    // The Burndown passes animateOnUpdate so pace changes stay lively.
    chart.update(animateRef.current ? "active" : "none");
  }, [type, dataJson, optionsJson]);
  return (
    <div className={`d26-chart ${className}`} style={{ height }}>
      <canvas ref={canvasRef} />
    </div>
  );
}

function Widget({ index, title, subtitle, children, className = "", actions, unavailable }) {
  const [ref, inView] = useInView({ threshold: 0.08 });
  const delay = Math.max(0, Math.min(index - 2, 12)) * 40;
  return (
    <section
      ref={ref}
      className={`d26-widget ${className} ${inView ? "is-revealed" : ""}`}
      style={{ "--reveal-delay": `${delay}ms` }}
    >
      <header className="d26-widget-head">
        <span className="d26-widget-index">WIDGET {String(index).padStart(2, "0")}</span>
        <div className="d26-widget-titles">
          <h2>{title}</h2>
          {subtitle && <p>{subtitle}</p>}
        </div>
        {actions}
      </header>
      <div className="d26-widget-body">
        {unavailable ? <div className="d26-unavailable">{unavailable}</div> : children}
      </div>
    </section>
  );
}

const Unavailable = ({ children }) => <div className="d26-unavailable">{children}</div>;

function KpiCard({ label, value, note, tone = "violet", icon, animatedValue, format, enabled = true, duration = 650 }) {
  const [display, setDisplay] = useState(() => (enabled && animatedValue != null ? 0 : animatedValue ?? 0));
  const displayRef = useRef(display);
  const rafRef = useRef(0);
  const startedRef = useRef(false);
  const firstValueRef = useRef(animatedValue);
  const [flash, setFlash] = useState(false);

  useEffect(() => {
    if (animatedValue == null) {
      setDisplay(0);
      displayRef.current = 0;
      return undefined;
    }
    if (!enabled) {
      setDisplay(animatedValue);
      displayRef.current = animatedValue;
      return undefined;
    }
    if (!startedRef.current) {
      startedRef.current = true;
      displayRef.current = 0;
      setDisplay(0);
    }
    const from = displayRef.current;
    const to = animatedValue;
    if (from === to) return undefined;
    const start = performance.now();
    const step = (now) => {
      const elapsed = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - elapsed, 3);
      const current = from + (to - from) * eased;
      displayRef.current = current;
      setDisplay(current);
      if (elapsed < 1) rafRef.current = requestAnimationFrame(step);
      else {
        displayRef.current = to;
        setDisplay(to);
      }
    };
    rafRef.current = requestAnimationFrame(step);
    return () => cancelAnimationFrame(rafRef.current);
  }, [animatedValue, enabled, duration]);

  useEffect(() => () => cancelAnimationFrame(rafRef.current), []);

  useEffect(() => {
    if (firstValueRef.current === animatedValue) return undefined;
    firstValueRef.current = animatedValue;
    setFlash(true);
    const timer = window.setTimeout(() => setFlash(false), 240);
    return () => window.clearTimeout(timer);
  }, [animatedValue]);

  const text = animatedValue == null ? value : format ? format(display) : String(display);
  return (
    <div className={`d26-kpi d26-kpi--${tone}`}>
      <div className="d26-kpi-top">
        <span>{label}</span>
        {icon && <i className="d26-kpi-icon">{icon}</i>}
      </div>
      <strong className={flash ? "d26-kpi-value is-flashing" : "d26-kpi-value"}>{text}</strong>
      {note && <small>{note}</small>}
    </div>
  );
}

function MediaDonut({ items, total, palette }) {
  const chartData = useMemo(() => ({
    labels: items.map((item) => item.label),
    datasets: [{
      data: items.map((item) => item.count),
      backgroundColor: items.map((item) => MEDIA_COLORS[item.key] || palette.accent),
      borderColor: palette.surface,
      borderWidth: 3,
      hoverOffset: 8,
    }],
  }), [items, palette]);
  const options = useMemo(() => chartBase(palette, {
      cutout: "70%",
      scales: {},
      plugins: {
      legend: { display: false },
      tooltip: { callbacks: { label: (ctx) => `${ctx.label}: ${fmt(ctx.parsed)}` } },
    },
  }), [palette]);
  return (
    <div className="d26-donut-wrap">
      <Chart type="doughnut" data={chartData} options={options} height={220} />
      <div className="d26-donut-center">
        <strong>{fmt(total)}</strong>
        <span>TOTAL</span>
      </div>
    </div>
  );
}

function StackedStatus({ items, total, palette }) {
  const safeTotal = total || items.reduce((sum, item) => sum + item.count, 0) || 1;
  return (
    <div className="d26-stacked">
      <div className="d26-stacked-bar">
        {items.map((item) => (
          <Bar
                    key={item.key}
                    className="d26-stacked-segment"
                    width={`${(item.count / safeTotal) * 100}%`}
                    background={STATUS_COLORS[item.key] || palette.accent}
                    style={{ opacity: item.count ? 1 : 0.18 }}
                    title={`${STATUS_LABELS[item.key] || item.label}: ${item.count}`}
                  />
        ))}
      </div>
      <div className="d26-stacked-legend">
        {items.map((item) => (
          <div className="d26-stacked-row" key={item.key}>
            <span className="d26-stacked-dot" style={{ background: STATUS_COLORS[item.key] || palette.accent }} />
            <span>{STATUS_LABELS[item.key] || item.label}</span>
            <b>{fmt(item.count)} <em>{Math.round((item.count / safeTotal) * 100)}%</em></b>
          </div>
        ))}
      </div>
    </div>
  );
}

function TierPyramid({ tiers, palette }) {
  const max = Math.max(1, ...tiers.map((tier) => tier.count));
  return (
    <div className="d26-pyramid">
      {tiers.map((tier, index) => {
              const profile = tiers.length <= 1 ? 0 : index / (tiers.length - 1);
                            const filled = tier.count > 0;
                            const width = filled ? 18 + profile * 72 + (tier.count / max) * 10 : 0;
                            return (
                              <div className="d26-pyramid-row" key={tier.tier}>
                                <span className="d26-pyramid-tier" style={{ color: TIER_COLORS[tier.tier] || palette.text }}>{tier.tier}</span>
                                <div className="d26-pyramid-track">
                                  <Bar
                                                                      width={`${width}%`}
                                                                      background={filled ? `linear-gradient(90deg, ${TIER_COLORS[tier.tier]}44, ${TIER_COLORS[tier.tier]}dd)` : "transparent"}
                                                                      style={{ boxShadow: filled ? `0 0 14px ${TIER_COLORS[tier.tier]}55` : "none" }}
                                                                    />
                                </div>
                                <span className="d26-pyramid-count">{fmt(tier.count)}</span>
                              </div>
                            );
            })}
    </div>
  );
}

function Leaderboard({ items, palette, emptyLabel = "No data" }) {
  if (!items.length) return <div className="d26-empty">{emptyLabel}</div>;
  const max = Math.max(1, ...items.map((item) => item.count));
  return (
    <div className="d26-leaderboard">
      {items.map((item, index) => (
        <div className="d26-leader-row" key={`${item.label}-${index}`}>
          <span className="d26-rank">#{index + 1}</span>
          <span className="d26-leader-name">{item.label}</span>
          <div className="d26-leader-track">
                      <Bar
                        width={`${(item.count / max) * 100}%`}
                        background={`linear-gradient(90deg, ${palette.accent}88, ${palette.secondary})`}
                      />
                    </div>
          <span className="d26-leader-value">{fmt(item.count)}</span>
        </div>
      ))}
    </div>
  );
}

function MarathonList({ items, unit, valueKey, watchedKey, palette, emptyLabel }) {
  if (!items.length) return <div className="d26-empty">{emptyLabel}</div>;
  const max = Math.max(1, ...items.map((item) => item[valueKey]));
  return (
    <div className="d26-marathons">
      {items.map((item, index) => (
        <div className="d26-marathon" key={`${item.title}-${index}`}>
          <div className="d26-marathon-head">
            <span className="d26-marathon-title"><b>#{index + 1}</b> {item.title}</span>
            <span className="d26-marathon-tier" style={{ color: TIER_COLORS[item.tier] || palette.text }}>{item.tier}</span>
            <b>{fmt(item[valueKey])} {unit}</b>
          </div>
          <div className="d26-marathon-track">
                      <Bar
                        width={`${(item[valueKey] / max) * 100}%`}
                        background={`linear-gradient(90deg, ${palette.accent}88, ${palette.secondary})`}
                      />
                      <Bar
                        className="d26-marathon-watched"
                        width={`${item[valueKey] ? Math.min(100, ((item[watchedKey] || 0) / item[valueKey]) * 100) : 0}%`}
                        background="rgba(255,255,255,0.55)"
                      />
                    </div>
          <div className="d26-marathon-sub">{fmt(item[watchedKey] || 0)} / {fmt(item[valueKey])} {unit} watched</div>
        </div>
      ))}
    </div>
  );
}

function SemiGauge({ label, value, total, color, sub, palette }) {
  const pct = total > 0 ? Math.min(100, (value / total) * 100) : 0;
  const radius = 78;
  const circumference = Math.PI * radius;
  const [mounted, setMounted] = useState(false);
  useEffect(() => {
    const id = requestAnimationFrame(() => setMounted(true));
    return () => cancelAnimationFrame(id);
  }, []);
  const offset = mounted ? circumference - (pct / 100) * circumference : circumference;
  return (
    <div className="d26-gauge">
      <svg viewBox="0 0 200 120" role="img" aria-label={`${label}: ${pct.toFixed(1)}%`}>
        <path d="M 14 104 A 86 86 0 0 1 186 104" fill="none" stroke="rgba(148,163,184,0.2)" strokeWidth="14" strokeLinecap="round" />
        <path
          d="M 14 104 A 86 86 0 0 1 186 104"
          fill="none"
          stroke={color}
          strokeWidth="14"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
                    style={{ transition: mounted ? "stroke-dashoffset 600ms ease" : "none" }}
        />
        <text x="100" y="86" textAnchor="middle" className="d26-gauge-value">{pct.toFixed(1)}%</text>
      </svg>
      <div className="d26-gauge-label">{label}</div>
      <div className="d26-gauge-sub">{sub}</div>
    </div>
  );
}

function ActivityFeed({ events, dateFormat, emptyLabel = "No recorded activity for the current filters." }) {
  if (!events.length) return <div className="d26-empty">{emptyLabel}</div>;
  return (
    <div className="d26-activity">
      {events.slice(0, 10).map((event) => (
        <div className="d26-activity-row" key={`${event.id}-${event.type}-${event.date}`}>
          <span
            className="d26-activity-dot"
            style={{ background: event.type === "completed" ? "#10b981" : event.type === "started" ? "#8b5cf6" : "#06b6d4" }}
          />
          <div className="d26-activity-copy">
            <strong>{event.title || "Untitled"}</strong>
            <span>{event.label} · {event.media}</span>
          </div>
          <time>{formatDate(event.date, dateFormat)}</time>
        </div>
      ))}
    </div>
  );
}

function Burndown({ burndown, palette }) {
  const [pace, setPace] = useState(burndown.defaultPace || 15);
  const units = Math.max(0, Number(burndown.units) || 0);
  const days = units > 0 ? Math.max(1, Math.ceil(units / pace)) : 0;
  const chartData = useMemo(() => {
    const points = Array.from({ length: 9 }, (_, index) => {
      const day = Math.round((days * index) / 8);
      return { day, remaining: Math.max(0, units - pace * day) };
    });
    return {
      labels: points.map((point) => `Day ${point.day}`),
      datasets: [{
        label: "Remaining units",
        data: points.map((point) => point.remaining),
        borderColor: palette.accent,
        backgroundColor: "rgba(139, 92, 246, 0.18)",
        fill: true,
        tension: 0.3,
        pointRadius: 3,
      }],
    };
  }, [burndown, pace, units, days, palette]);
  const options = useMemo(() => chartBase(palette, {
    plugins: {
      legend: { display: false },
      tooltip: { callbacks: { label: (ctx) => `${fmt(ctx.parsed.y)} units remaining` } },
    },
    scales: {
      x: { grid: { display: false }, ticks: { maxTicksLimit: 6 } },
      y: { beginAtZero: true, grid: { color: palette.grid } },
    },
  }), [palette]);
  return (
    <div className="d26-burndown">
      <div className="d26-burndown-head">
        <div><span>Backlog</span><strong>{burndown.backlog} titles</strong></div>
        <div><span>Units</span><strong>{fmt(units)}</strong></div>
        <div><span>Est. clearance</span><strong>{days ? `${fmt(days)} days` : "—"}</strong></div>
      </div>
      <label className="d26-pace">
        <span>Daily pace</span>
        <input type="range" min="2" max="60" value={pace} onChange={(event) => setPace(Number(event.target.value))} />
        <strong>{pace} units/day</strong>
      </label>
      <div className="d26-burndown-basis">{burndown.basis}</div>
      <Chart type="line" data={chartData} options={options} height={190} animateOnUpdate />
    </div>
  );
}

function Constellation({ edges, genres, palette, motionAllowed = true }) {
  const nodes = useMemo(
    () => genres.slice(0, 8).map((genre, index) => ({
      ...genre,
      angle: (index / 8) * Math.PI * 2 - Math.PI / 2,
    })),
    [genres],
  );
  const [hover, setHover] = useState(null);
  const width = 340;
  const height = 250;
  const cx = width / 2;
  const cy = height / 2;
  const rx = 128;
  const ry = 96;
  const position = (name) => {
    const node = nodes.find((item) => item.label === name);
    if (!node) return null;
    return { x: cx + Math.cos(node.angle) * rx, y: cy + Math.sin(node.angle) * ry };
  };
  const visibleEdges = edges.filter((edge) => position(edge.source) && position(edge.target));
  return (
    <div className="d26-constellation">
      <svg viewBox={`0 0 ${width} ${height}`} className="d26-constellation-svg">
        {visibleEdges.map((edge, index) => {
          const source = position(edge.source);
          const target = position(edge.target);
          const highlight = hover === null || hover === edge.source || hover === edge.target;
          return (
            <path
              key={`${edge.source}-${edge.target}-${index}`}
              d={`M ${source.x} ${source.y} Q ${cx} ${cy} ${target.x} ${target.y}`}
              fill="none"
              stroke={highlight ? palette.accent : "#334155"}
              strokeWidth={highlight ? 1.2 + Math.min(4, edge.weight / 25) : 0.8}
              opacity={highlight ? 0.9 : 0.16}
            />
          );
        })}
                {motionAllowed
                  ? visibleEdges.map((edge, index) => {
                      const source = position(edge.source);
                      const target = position(edge.target);
                      return (
                        <circle
                          key={`packet-${edge.source}-${edge.target}-${index}`}
                          cx={source.x}
                          cy={source.y}
                          r="2.4"
                          fill={palette.secondary}
                          opacity="0.9"
                        >
                          <animateMotion
                            dur={`${4 + (index % 5) * 0.8}s`}
                            begin={`-${(index % 7) * 0.4}s`}
                            repeatCount="indefinite"
                            path={`M ${source.x} ${source.y} Q ${cx} ${cy} ${target.x} ${target.y}`}
                          />
                        </circle>
                      );
                    })
                  : null}
                {nodes.map((node) => {
          const point = position(node.label);
          return (
            <g
              key={node.label}
              onMouseEnter={() => setHover(node.label)}
              onMouseLeave={() => setHover(null)}
              style={{ cursor: "pointer" }}
            >
              <circle
                cx={point.x}
                cy={point.y}
                r={5 + Math.sqrt(node.count) * 1.4}
                fill="rgba(9,11,16,0.9)"
                stroke={hover === node.label ? palette.accent : "#64748b"}
                strokeWidth={hover === node.label ? 2.5 : 1.2}
              />
              <text x={point.x} y={point.y - 12} textAnchor="middle" className="d26-constellation-label">
                {node.label}
              </text>
            </g>
          );
        })}
      </svg>
      <div className="d26-constellation-focus">
        {hover ? `FOCUS: ${hover.toUpperCase()}` : "ALL SYNAPSES"}
      </div>
    </div>
  );
}

function VelocityHeatmap({ heatmap, palette }) {
  const max = Math.max(1, heatmap.max || 0);
  return (
    <div className="d26-velocity">
      <div className="d26-velocity-stats">
        <div><span>STREAK</span><strong>{heatmap.streak} days</strong></div>
        <div><span>LAST ACTIVE</span><strong>{heatmap.lastActive ? shortDate(heatmap.lastActive) : "—"}</strong></div>
        <div><span>TODAY</span><strong>{heatmap.today}</strong></div>
      </div>
      <div className="d26-velocity-grid" style={{ gridTemplateColumns: "30px repeat(7, minmax(0, 1fr))" }}>
        <span />
        {DAY_NAMES.map((day) => <span key={day} className="d26-velocity-day">{day}</span>)}
        {heatmap.weeks.map((week, weekIndex) => (
          <Fragment key={`${week.label}-${weekIndex}`}>
            <span className="d26-velocity-week">{week.label}</span>
            {week.cells.map((cell, dayIndex) => (
              <div
                key={`${week.label}-${dayIndex}`}
                className={`d26-velocity-cell ${weekIndex === 11 && dayIndex === 6 ? "is-today" : ""}`}
                style={{
                                  background: cell
                                    ? `rgba(139, 92, 246, ${0.14 + (cell / max) * 0.8})`
                                    : "rgba(30, 41, 59, 0.55)",
                                  "--cell-delay": `${Math.min(weekIndex * 10 + dayIndex * 4, 240)}ms`,
                                }}
                title={`${week.label} ${DAY_NAMES[dayIndex]}: ${cell} episode/chapter update${cell === 1 ? "" : "s"}`}
              />
            ))}
          </Fragment>
        ))}
      </div>
      <div className="d26-velocity-legend">
        <span>Less</span>
        <i /><i /><i /><i />
        <span>More</span>
        <span className="d26-velocity-today">Today ●</span>
      </div>
    </div>
  );
}

function DbCoverage({ items, palette }) {
  if (!items.length || items.every((item) => item.count === 0)) {
    return <Unavailable>No metadata coverage recorded for the current selection.</Unavailable>;
  }
  const max = Math.max(1, ...items.map((item) => item.count));
  return (
    <div className="d26-db-coverage">
      {items.map((item) => (
        <div className="d26-db-row" key={item.label}>
          <div className="d26-db-head">
            <span>{item.label}</span>
            <b>{fmt(item.count)} <em>({item.percent}%)</em></b>
          </div>
          <div className="d26-db-track">
                      <Bar
                        width={`${(item.count / max) * 100}%`}
                        background={item.color}
                      />
                    </div>
        </div>
      ))}
    </div>
  );
}

function FormatTreemap({ formats, palette }) {
  if (!formats.length) return <Unavailable>No format metadata for the current selection.</Unavailable>;
  const total = formats.reduce((sum, item) => sum + item.count, 0) || 1;
  return (
      <>
        <div className="d26-treemap">
          {formats.map((item, index) => {
            const span = Math.max(2, Math.min(6, Math.round((item.count / total) * 12)));
            return (
              <div
                key={item.key}
                className="d26-treemap-tile"
                style={{
                  gridColumn: `span ${span}`,
                  minHeight: `${70 + (item.count / total) * 150}px`,
                  background: `linear-gradient(145deg, ${palette.accent}44, ${palette.accent}11)`,
                  borderColor: `${palette.accent}66`,
                }}
                title={`${item.label}: ${fmt(item.count)}`}
              >
                <span>{item.label}</span>
                <strong>{fmt(item.count)}</strong>
                <small>{Math.round((item.count / total) * 100)}%</small>
              </div>
            );
          })}
        </div>
        <div className="d26-treemap-legend">
          {formats.map((item, index) => (
            <span key={item.key}>
              <i style={{ background: palette.series[index % palette.series.length] }} />
              {item.label} <b>{fmt(item.count)}</b>
            </span>
          ))}
        </div>
      </>
    );
}

function DecadeMomentum({ rows, palette, excluded = 0 }) {
  if (!rows.length) return <Unavailable>No release-decade data for the current selection.</Unavailable>;
  const mediaKeys = [
    ["anime", "Anime", palette.series[0]],
    ["manga", "Manga", palette.series[1]],
    ["manhwa", "Manhwa", palette.series[2]],
    ["manhua", "Manhua", palette.series[3]],
  ];
  const dominant = rows.reduce((best, row) => (row.total > best.total ? row : best), rows[0]);
  return (
    <div className="d26-decades">
      <div className="d26-decade-badge">
                Dominant {dominant.decade}: {Math.round((dominant.total / rows.reduce((sum, row) => sum + row.total, 0)) * 100)}%
              </div>
      {rows.map((row) => (
        <div className="d26-decade" key={row.decade}>
          <div className="d26-decade-head">
            <span>{row.decade}</span>
            <span>{fmt(row.total)}</span>
          </div>
          <div className="d26-decade-track">
            {mediaKeys.map(([key, label, color]) => (
              <Bar
                              key={key}
                              title={`${label}: ${fmt(row[key] || 0)}`}
                              width={`${row.total ? ((row[key] || 0) / row.total) * 100 : 0}%`}
                              background={color}
                            />
            ))}
          </div>
        </div>
      ))}
      <div className="d26-decade-legend">
              {mediaKeys.map(([key, label]) => <span key={key}><i style={{ background: palette.series[key === "anime" ? 0 : key === "manga" ? 1 : key === "manhwa" ? 2 : 3] }} />{label}</span>)}
            </div>
            {excluded ? <div className="d26-note">{fmt(excluded)} title(s) without a release year are not shown.</div> : null}
          </div>
        );
      }

function Dashboard26({
  api,
  variant = "classic",
  onBack,
  onRecommendations,
  onOpenRecord,
    dateFormat = "DD/MM/YYYY",
    motionAllowed = true,
  }) {
    const palette = usePalette(variant);
    const prefersReducedMotion = useReducedMotion();
    const settingsReduceMotion = useMemo(() => {
      if (typeof window === "undefined") return false;
      const settings = window.AV_settings || {};
      return settings.reduce === true || settings.animations === false;
    }, []);
    const canAnimate = motionAllowed !== false && !prefersReducedMotion && !settingsReduceMotion;
    const [filters, setFilters] = useState(ALL_FILTERS);
  const [query, setQuery] = useState("");
  const [debouncedQuery, setDebouncedQuery] = useState("");
  const [tick, setTick] = useState(0);
  const [refreshing, setRefreshing] = useState(false);
  const refreshTimer = useRef(0);
  useEffect(() => () => window.clearTimeout(refreshTimer.current), []);

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedQuery(query), 220);
    return () => clearTimeout(timer);
  }, [query]);

  const effectiveFilters = useMemo(
    () => ({ ...filters, query: debouncedQuery }),
    [filters, debouncedQuery],
  );
  const filterKey = JSON.stringify(effectiveFilters);

  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    if (!api) {
      setLoading(false);
      setError("The AnimeVault Python bridge is unavailable.");
      return undefined;
    }
    let current = true;
    setLoading(true);
    setError("");
    api.getDashboard(filterKey, (raw) => {
      if (!current) return;
      try {
        const parsed = JSON.parse(raw);
        if (parsed?.error) throw new Error(parsed.error);
        if (!parsed?.kpis) throw new Error("Dashboard response is incomplete.");
        setData(parsed);
        window.__dashboardData = parsed;
        setError("");
      } catch (requestError) {
        setData(null);
        window.__dashboardError = requestError.message || "Could not read dashboard data.";
        setError(window.__dashboardError);
      } finally {
        if (current) setLoading(false);
      }
    });
    return () => { current = false; };
  }, [api, filterKey, tick]);

  useEffect(() => {
    if (!api?.dashboardChanged?.connect) return undefined;
    const changed = () => setTick((value) => value + 1);
    api.dashboardChanged.connect(changed);
    return () => api.dashboardChanged.disconnect?.(changed);
  }, [api]);

  const refresh = () => {
      if (refreshing) return;
      setRefreshing(true);
      window.clearTimeout(refreshTimer.current);
      if (api?.refreshDashboard) api.refreshDashboard();
      else setTick((value) => value + 1);
      refreshTimer.current = window.setTimeout(() => setRefreshing(false), 700);
    };

  const updateFilter = (key, value) => setFilters((current) => ({ ...current, [key]: value }));
  const resetFilters = () => {
    setFilters(ALL_FILTERS);
    setQuery("");
    setDebouncedQuery("");
  };
  const options = data?.options || {};
  const mediaCounts = data?.mediaCounts || [];
  const totalAll = data?.totalAll ?? data?.allCount ?? 0;
  const mediaFilter = effectiveFilters.media;
  const kpis = data?.kpis || {};
  const watchHours = data?.watchHours;
  const heatmap = data?.velocityHeatmap;
  const burndown = data?.burndown;
  const lifecycle = data?.lifecycle;
  const dbCoverage = data?.dbCoverage || [];
  const roiTitles = data?.roiTitles || [];
  const genreTier = data?.genreTier || [];
  const dna = data?.dna;
  const marathons = data?.marathons || { anime: [], reading: [] };
  const decadeRows = data?.decadeBreakdown || [];
  const constellations = data?.genreCooccurrence || [];
  const genres = data?.genres || [];
  const statuses = data?.statusCounts || data?.status || [];
  const matrix = data?.statusByMedia || {};
  const tiers = data?.tiersAll || data?.tiers || [];
  const formats = data?.formats || [];
  const seasons = data?.seasons || [];
  const rewatchItems = data?.rewatches || [];
  const runtime = data?.runtimes;
  const timeline = data?.years || [];
  const topTitles = data?.radial?.titles || [];
  const rankings = data?.radial?.rankings || [];
  const activityFeed = data?.activityFeed || data?.activity || [];
  const activitySpark = data?.activitySpark;

  const mediaChartData = useMemo(() => ({
    labels: (data?.media || []).map((item) => item.label),
    datasets: [{
      data: (data?.media || []).map((item) => item.count),
      backgroundColor: (data?.media || []).map((item) => MEDIA_COLORS[item.key] || palette.accent),
      borderColor: palette.surface,
      borderWidth: 3,
      hoverOffset: 8,
    }],
  }), [data, palette]);
  const releaseChartData = useMemo(() => ({
    labels: timeline.map((item) => String(item.year)),
    datasets: [{
      label: "Titles",
      data: timeline.map((item) => item.count),
      borderColor: palette.accent,
      backgroundColor: `${palette.accent}33`,
      borderWidth: 2.5,
      fill: true,
      tension: 0.35,
    }],
  }), [timeline, palette]);
  const genreChartData = useMemo(() => ({
    labels: genres.slice(0, 12).map((item) => item.label),
    datasets: [{
      label: "Entries",
      data: genres.slice(0, 12).map((item) => item.count),
      backgroundColor: `${palette.accent}66`,
      borderColor: palette.accent,
      borderWidth: 2,
      pointBackgroundColor: palette.secondary,
      pointBorderColor: palette.surface,
      pointRadius: 4,
    }],
  }), [genres, palette]);
  const seasonalChartData = useMemo(() => ({
    labels: seasons.map((item) => item.label),
    datasets: [{
      data: seasons.map((item) => item.count),
      backgroundColor: seasons.map((item, index) => `${SEASON_COLORS[index % SEASON_COLORS.length]}99`),
      borderColor: palette.surface,
      borderWidth: 1.5,
    }],
  }), [seasons, palette]);
  const progressChartData = useMemo(() => ({
    labels: (data?.progressBuckets?.buckets || []).map((item) => item.label),
    datasets: [{
      label: "Titles",
      data: (data?.progressBuckets?.buckets || []).map((item) => item.count),
      backgroundColor: [palette.series[0], palette.series[1], palette.series[2], palette.series[3], palette.series[4], palette.series[5]],
      borderRadius: 8,
      borderWidth: 1,
      borderColor: palette.surface,
    }],
  }), [data, palette]);
  const rewatchChartData = useMemo(() => ({
    labels: rewatchItems.map((item) => item.label),
    datasets: [{
      label: "Titles",
      data: rewatchItems.map((item) => item.count),
      backgroundColor: rewatchItems.map((item, index) => palette.series[index % palette.series.length]),
      borderRadius: 6,
    }],
  }), [rewatchItems, palette]);
  const runtimeChartData = useMemo(() => ({
    labels: (runtime?.buckets || []).map((item) => item.label),
    datasets: [{
      label: "Anime",
      data: (runtime?.buckets || []).map((item) => item.count),
      borderColor: "#10b981",
      backgroundColor: "rgba(16, 185, 129, 0.18)",
      borderWidth: 2.5,
      fill: true,
      tension: 0.4,
      pointRadius: 4,
    }],
  }), [runtime]);
  const genreTierChartData = useMemo(() => ({
    datasets: [{
      label: "Genres",
      data: genreTier
        .filter((item) => Number.isFinite(item.avgTier))
        .map((item) => ({
          x: item.count,
          y: item.avgTier,
          r: Math.max(6, Math.min(24, (item.sPlus || 0) * 1.4)),
          label: item.label,
          count: item.count,
          sPlus: item.sPlus,
        })),
      backgroundColor: `${palette.accent}88`,
      borderColor: palette.accent,
      borderWidth: 1.5,
    }],
  }), [genreTier, palette]);
  const dnaChartData = useMemo(() => ({
    labels: (dna?.scores || []).map((item) => item.label),
    datasets: [{
      label: "DNA percentile",
      data: (dna?.scores || []).map((item) => item.value),
      backgroundColor: `${palette.secondary}3d`,
      borderColor: palette.secondary,
      borderWidth: 2,
      pointBackgroundColor: "#f43f5e",
      pointBorderColor: palette.surface,
      pointRadius: 4,
    }],
  }), [dna, palette]);
  const roiChartData = useMemo(() => ({
    datasets: [{
      label: "Vault titles",
      data: roiTitles.map((item) => ({
        x: item.units,
        y: item.tierNum,
        r: Math.max(4, Math.min(24, Math.sqrt(item.units) * 2.2)),
        title: item.title,
        tier: item.tier,
        media: item.media,
        watched: item.watched,
      })),
      backgroundColor: roiTitles.map((item) => MEDIA_COLORS[String(item.media || "").toLowerCase()] || palette.accent),
      borderColor: "#ffffff",
      borderWidth: 1.2,
    }],
  }), [roiTitles, palette]);

  const releaseOptions = useMemo(() => chartBase(palette, {
    plugins: {
      legend: { display: false },
      tooltip: { callbacks: { label: (ctx) => `${fmt(ctx.parsed.y)} titles` } },
    },
    scales: {
      x: { grid: { color: palette.grid }, ticks: { maxTicksLimit: 10 } },
      y: { beginAtZero: true, grid: { color: palette.grid } },
    },
  }), [palette]);
  const genreOptions = useMemo(() => chartBase(palette, {
    plugins: { legend: { display: false } },
    scales: {
      r: {
        angleLines: { color: palette.grid },
        grid: { color: palette.grid },
        pointLabels: { color: palette.text, font: { size: 10, weight: "600" } },
        ticks: { display: false, backdropColor: "transparent" },
      },
    },
  }), [palette]);
  const seasonalOptions = useMemo(() => chartBase(palette, {
    plugins: { legend: { display: false } },
    scales: {
      r: {
        grid: { color: palette.grid },
        ticks: { display: false, backdropColor: "transparent" },
      },
    },
  }), [palette]);
  const progressOptions = useMemo(() => chartBase(palette, {
    plugins: {
      legend: { display: false },
      tooltip: { callbacks: { label: (ctx) => `${fmt(ctx.parsed.y)} titles` } },
    },
    scales: {
      x: { grid: { display: false }, ticks: { maxTicksLimit: 8 } },
      y: { beginAtZero: true, grid: { color: palette.grid } },
    },
  }), [palette]);
  const rewatchOptions = useMemo(() => chartBase(palette, {
    indexAxis: "y",
    plugins: {
      legend: { display: false },
      tooltip: { callbacks: { label: (ctx) => `${fmt(ctx.parsed.x)} titles` } },
    },
    scales: {
      x: { beginAtZero: true, grid: { color: palette.grid } },
      y: { grid: { display: false } },
    },
  }), [palette]);
  const runtimeOptions = useMemo(() => chartBase(palette, {
    plugins: {
      legend: { display: false },
      tooltip: { callbacks: { label: (ctx) => `${fmt(ctx.parsed.y)} anime` } },
    },
    scales: {
      x: { grid: { display: false } },
      y: { beginAtZero: true, grid: { color: palette.grid } },
    },
  }), [palette]);
  const genreTierOptions = useMemo(() => chartBase(palette, {
    plugins: {
      legend: { display: false },
      tooltip: {
        callbacks: {
          label: (ctx) => {
            const raw = ctx.raw;
            return `${raw.label}: ${fmt(raw.count)} titles · avg tier ${Number(raw.y).toFixed(1)} · S+ ${fmt(raw.sPlus)}`;
          },
        },
      },
    },
    scales: {
      x: { title: { display: true, text: "Genre volume", color: palette.text }, grid: { color: palette.grid } },
      y: {
        min: 5.5,
        max: 10.5,
        title: { display: true, text: "Average tier (SSS=10 → F=1)", color: palette.text },
        grid: { color: palette.grid },
        ticks: { stepSize: 1 },
      },
    },
  }), [palette]);
  const dnaOptions = useMemo(() => chartBase(palette, {
    plugins: { legend: { display: false } },
    scales: {
      r: {
        min: 0,
        max: 100,
        angleLines: { color: palette.grid },
        grid: { color: palette.grid },
        pointLabels: { color: palette.text, font: { size: 10, weight: "600" } },
        ticks: { display: false, backdropColor: "transparent" },
      },
    },
  }), [palette]);
  const roiOptions = useMemo(() => chartBase(palette, {
    plugins: {
      legend: { display: false },
      tooltip: {
        callbacks: {
          label: (ctx) => {
            const raw = ctx.raw;
            return `${raw.title} (${raw.media}) · ${fmt(raw.x)} ${raw.media === "Anime" ? "ep" : "ch"} · tier ${raw.tier} · ${fmt(raw.watched)} watched`;
          },
        },
      },
    },
    scales: {
      x: { beginAtZero: true, title: { display: true, text: "Episodes / chapters", color: palette.text }, grid: { color: palette.grid } },
      y: {
        min: 5.5,
        max: 10.5,
        title: { display: true, text: "Tier rank", color: palette.text },
        grid: { color: palette.grid },
        ticks: { stepSize: 1, callback: (value) => ({ 10: "SSS", 9: "SS", 8: "S", 7: "A", 6: "B", 5: "C", 4: "D", 3: "E", 2: "F" }[value] || "") },
      },
    },
  }), [palette]);

  const filterSelect = (key, label, optionsList) => (
    <label className="d26-filter">
      <span>{label}</span>
      <select value={effectiveFilters[key]} onChange={(event) => updateFilter(key, event.target.value)}>
        {withAll("All", optionsList).map((option) => (
          <option key={option.value} value={option.value}>{option.label}</option>
        ))}
      </select>
    </label>
  );

  return (
    <div className={`d26-app d26-app--${variant}`} data-variant={variant} data-motion={canAnimate ? "on" : "off"}>
      <header className="d26-header">
        <div className="d26-brand">
          <div className="d26-logo">◈</div>
          <div>
            <h1>AnimeVault Telemetry &amp; Analytics Hub</h1>
            <p>Real collection analytics · 26 interactive widgets · {totalAll} entries</p>
          <span className={`d26-experience d26-experience--${variant}`}>
            {variant === "gacha" ? "Gacha Vault" : "Classic Library"}
          </span>
          </div>
        </div>
        <div className="d26-controls">
          <div className="d26-media-pills" role="group" aria-label="Media filter">
            <button
              type="button"
              className={`d26-pill ${mediaFilter === "all" ? "is-active" : ""}`}
              onClick={() => updateFilter("media", "all")}
            >
              All Media <span>{fmt(totalAll)}</span>
            </button>
            {mediaCounts.map((item) => (
              <button
                type="button"
                key={item.key}
                className={`d26-pill ${mediaFilter === item.key ? "is-active" : ""}`}
                onClick={() => updateFilter("media", item.key)}
              >
                {item.label} <span>{fmt(item.count)}</span>
              </button>
            ))}
          </div>
          <label className="d26-search">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 21l-4.35-4.35M17 11a6 6 0 10-12 0 6 6 0 0012 0z" /></svg>
            <input
              type="search"
              value={query}
              placeholder="Search title, genre, studio, author…"
              onChange={(event) => setQuery(event.target.value)}
              aria-label="Search dashboard"
            />
          </label>
          <button type="button" className={`d26-btn ${refreshing ? "is-refreshing" : ""}`} onClick={refresh}>
            {refreshing ? "Refreshing…" : "Refresh"}
          </button>
          {onBack && <button type="button" className="d26-btn" onClick={onBack}>← Library</button>}
          {onRecommendations && <button type="button" className="d26-btn d26-btn--go" onClick={onRecommendations}>Recommendations</button>}
        </div>
        <div className={`d26-sync ${loading ? "is-updating" : ""}`}>
          {data ? `Updated ${new Date(data.updatedAt).toLocaleTimeString()}` : "Waiting for bridge"}
          <span className="d26-sync-dot" />
          {loading ? "Updating…" : "Synced from library"}
        </div>
      </header>

      <details className="d26-morefilters">
        <summary>More filters</summary>
        <div className="d26-morefilters-row">
          {filterSelect("status", "Status", [
            { value: "planned", label: "Plan to Watch" },
            { value: "hold", label: "On Hold" },
            { value: "done", label: "Completed" },
            { value: "dropped", label: "Dropped" },
            { value: "active", label: "Watching" },
          ])}
          {filterSelect("format", "Format", (options.format || []).map((item) => ({ value: item.value, label: item.label })))}
          {filterSelect("genre", "Genre", (options.genre || []).map((item) => ({ value: item.value, label: item.label })))}
          {filterSelect("year", "Year", (options.year || []).map((item) => ({ value: item.value, label: item.label })))}
          {filterSelect("dates", "Recorded dates", [
            { value: "30d", label: "Last 30 days" },
            { value: "90d", label: "Last 90 days" },
            { value: "365d", label: "Last year" },
          ])}
          {filterSelect("activity_type", "Activity type", [
            { value: "started", label: "Started" },
            { value: "last_progress", label: "Last progress" },
            { value: "completed", label: "Completed" },
          ])}
          {filterSelect("tier", "Tier", TIER_ORDER.map((tier) => ({ value: tier, label: tier })))}
          {filterSelect("rating", "Rating", [
            { value: "0-2", label: "0–2" }, { value: "2-4", label: "2–4" },
            { value: "4-6", label: "4–6" }, { value: "6-8", label: "6–8" }, { value: "8-10", label: "8–10" },
            { value: "unrated", label: "Not rated" },
          ])}
          {filterSelect("completion", "Completion", [
            { value: "not_started", label: "Not started" },
            { value: "in_progress", label: "In progress" },
            { value: "complete", label: "Complete" },
            { value: "unknown", label: "Unknown" },
          ])}
          <label className="d26-filter">
            <span>Favorite</span>
            <select value={effectiveFilters.favorite} onChange={(event) => updateFilter("favorite", event.target.value)}>
              <option value="all">All</option>
              <option value="yes">Favorites only</option>
              <option value="no">Not favorites</option>
            </select>
          </label>
          <button type="button" className="d26-btn" onClick={resetFilters}>Reset</button>
        </div>
      </details>

      {error && <div className="d26-error" role="alert">{error} <button type="button" className="d26-btn" onClick={refresh}>Retry</button></div>}
      {loading && !data && <div className="d26-loading" role="status">Loading dashboard…</div>}

      {data && (
        <>
          <div className="d26-kpi-head">
            <span className="d26-widget-index">WIDGET 01</span>
            <h2>Animated KPI Ticker &amp; Watch-Hour Odometer</h2>
            <span>Watch hours use stored anime durations; print reading time is not tracked.</span>
          </div>
          <div className="d26-kpis">
            <KpiCard label="Total Entries" value={fmt(kpis.total)} animatedValue={kpis.total} format={fmt} enabled={canAnimate} note={`${fmt(kpis.categoryTotals?.anime || 0)} anime · ${fmt(kpis.categoryTotals?.manga || 0)} manga · ${fmt(kpis.categoryTotals?.manhwa || 0)} manhwa · ${fmt(kpis.categoryTotals?.manhua || 0)} manhua`} tone="violet" icon="▤" />
                        <KpiCard label="Episodes Watched" value={fmt(kpis.episodes?.[0])} animatedValue={kpis.episodes?.[0]} format={fmt} enabled={canAnimate} note={`of ${fmt(kpis.episodes?.[1])} total`} tone="cyan" icon="▶" />
                        <KpiCard label="Chapters Read" value={fmt(kpis.chapters?.[0])} animatedValue={kpis.chapters?.[0]} format={fmt} enabled={canAnimate} note={`of ${fmt(kpis.chapters?.[1])} total`} tone="emerald" icon="▤" />
                        <KpiCard
                          label="Watch Hours"
                          value={watchHours?.hours == null ? "—" : `${fmt(watchHours.hours, 1)}h`}
                          animatedValue={watchHours?.hours}
                          format={(value) => `${fmt(value, 1)}h`}
                          enabled={canAnimate}
                          note={watchHours?.hours == null ? "No anime duration metadata" : `${fmt(watchHours.tracked)} anime with duration`}
                          tone="amber"
                          icon="◷"
                        />
                        <KpiCard label="Avg Progress" value={kpis.progressPercent == null ? "—" : `${fmt(kpis.progressPercent, 1)}%`} animatedValue={kpis.progressPercent} format={(value) => `${fmt(value, 1)}%`} enabled={canAnimate} note={`${fmt(kpis.completed)} completed · ${fmt(kpis.inProgress)} in progress`} tone="indigo" icon="✓" />
                        <KpiCard label="Favorites" value={fmt(kpis.favorites)} animatedValue={kpis.favorites} format={fmt} enabled={canAnimate} note={`${fmt(kpis.tiered)} tiered · ${fmt(kpis.uniqueGenres)} genres`} tone="rose" icon="♥" />
          </div>

          <div className="d26-toptitles">
            <div className="d26-toptitles-head">
              <div><span className="d26-widget-index">LIBRARY RANKING</span><h2>Titles in the current selection</h2></div>
                            <label>
                              Ranking
                <select value={effectiveFilters.ranking} onChange={(event) => updateFilter("ranking", event.target.value)}>
                  {rankings.length
                  ? rankings.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)
                  : <option value="title_asc">Title A→Z</option>}
                </select>
              </label>
            </div>
            {topTitles.length ? (
              <ol>
                {topTitles.slice(0, 6).map((item, index) => (
                  <li key={`${item.id}-${index}`}>
                    <button type="button" onClick={() => onOpenRecord?.(item.id)}>
                      <span className="d26-rank">#{index + 1}</span>
                      <span className="d26-title">{item.title}</span>
                      <span className="d26-media">{item.media}</span>
                      <span className="d26-progress">{fmt(item.progress)}/{fmt(item.total)}</span>
                    </button>
                  </li>
                ))}
              </ol>
            ) : <div className="d26-empty">No titles match the current filters.</div>}
          </div>

          <main className="d26-grid">
            <Widget index={2} title="Media Type Donut Ring" subtitle="Real media-category counts for the current selection." className="span-4">
              <MediaDonut items={data?.media || []} total={kpis.total} palette={palette} />
              <div className="d26-legend">
                {(data?.media || []).map((item) => (
                  <span key={item.key}><i style={{ background: MEDIA_COLORS[item.key] }} />{item.label} <b>{fmt(item.count)}</b></span>
                ))}
              </div>
            </Widget>

            <Widget index={3} title="Vault Status Stacked Distribution" subtitle="Independent current states, not sequential stages." className="span-4">
              <StackedStatus items={statuses} total={kpis.total} palette={palette} />
            </Widget>

            <Widget index={4} title="Tier Ranking Pyramid (SSS → F)" subtitle="User-assigned tiers; unranked titles are not counted." className="span-4">
              <TierPyramid tiers={tiers} palette={palette} />
            </Widget>

            <Widget index={5} title="Release Year Timeline Area Spline" subtitle="Recorded release years for the current selection." className="span-7">
              {timeline.length ? <Chart type="line" data={releaseChartData} options={releaseOptions} height={250} /> : <Unavailable>No release-year metadata for the current selection.</Unavailable>}
            </Widget>

            <Widget index={6} title="Top 12 Genres Radar / Spider Web" subtitle="Genre affinity across the current selection." className="span-5">
              {genres.length > 2 ? <Chart type="radar" data={genreChartData} options={genreOptions} height={250} /> : <Unavailable>At least three genres are needed for a radar.</Unavailable>}
            </Widget>

            <Widget index={7} title="Top Animation Studios Leaderboard" subtitle="Production counts from stored studio metadata." className="span-5">
              <Leaderboard items={data?.studios || []} palette={palette} emptyLabel="No studio metadata tracked for the current selection." />
            </Widget>

            <Widget index={8} title="Seasonal Release Compass" subtitle="Anime season distribution (Winter, Spring, Summer, Fall)." className="span-3">
              {seasons.some((item) => item.count) ? (
                <>
                  <Chart type="polarArea" data={seasonalChartData} options={seasonalOptions} height={240} />
                  <div className="d26-legend">
                    {seasons.map((item, index) => (
                                          <span key={item.key}>
                                            <i style={{ background: SEASON_COLORS[index % SEASON_COLORS.length] }} />
                        {item.label} <b>{fmt(item.count)}</b>
                      </span>
                    ))}
                  </div>
                </>
              ) : <Unavailable>No season metadata for the current selection.</Unavailable>}
            </Widget>

            <Widget index={9} title="Format Breakdown Treemap" subtitle="Proportional format tiles from anime formats and literature formats." className="span-4">
              <FormatTreemap formats={formats} palette={palette} />
            </Widget>

            <Widget index={10} title="Completion Progress Distribution Histogram" subtitle="Progress buckets; titles without a total are excluded from the bars." className="span-6">
              {data?.progressBuckets?.known ? (
                <>
                  <Chart type="bar" data={progressChartData} options={progressOptions} height={240} />
                  <div className="d26-note">
                    {fmt(data.progressBuckets.unknown)} title(s) without a progress total are not shown in the histogram.
                  </div>
                </>
              ) : <Unavailable>No title has a usable progress total.</Unavailable>}
            </Widget>

            <Widget index={11} title="Media × Status Matrix Heatmap" subtitle="Counts by media category and current status." className="span-6">
              <div className="d26-heatmap-scroll">
                <table className="d26-heatmap">
                  <thead>
                    <tr><th>Media</th>{STATUS_ORDER.map((status) => <th key={status}>{STATUS_LABELS[status]}</th>)}<th>Total</th></tr>
                  </thead>
                  <tbody>
                    {MEDIA_ORDER.map((media) => {
                                          const row = matrix[media] || {};
                                          const mediaIndex = MEDIA_ORDER.indexOf(media);
                                          const rowTotal = STATUS_ORDER.reduce((sum, status) => sum + (row[status] || 0), 0);
                                          return (
                        <tr key={media}>
                          <th className="d26-heatmap-media">{media}</th>
                          {STATUS_ORDER.map((status) => {
                                                      const value = row[status] || 0;
                                                      const intensity = Math.min(1, value / Math.max(1, ...MEDIA_ORDER.map((key) => Object.values(matrix[key] || {}).reduce((sum, item) => sum + (item || 0), 0))));
                                                      const statusIndex = STATUS_ORDER.indexOf(status);
                                                      return (
                              <td
                                key={status}
                                className="d26-heatmap-cell"
                                style={{
                                  background: `rgba(139, 92, 246, ${0.08 + intensity * 0.72})`,
                                  color: intensity > 0.55 ? "#fff" : palette.text,
                                  "--cell-delay": `${Math.min(mediaIndex * 8 + statusIndex * 6, 220)}ms`,
                                }}
                                title={`${media} · ${STATUS_LABELS[status]}: ${value}`}
                              >
                                {value}
                              </td>
                            );
                          })}
                          <td className="d26-heatmap-total">{fmt(rowTotal)}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </Widget>

            <Widget index={12} title="Top 10 Marathon Anime Bar Race" subtitle="Anime with the largest stored episode commitments." className="span-6">
              <MarathonList items={marathons.anime} unit="ep" valueKey="episodes" watchedKey="watched" palette={palette} emptyLabel="No anime episode totals tracked." />
            </Widget>

            <Widget index={13} title="Top 10 Longest Reading Marathons" subtitle="Literature with the largest stored chapter commitments." className="span-6">
              <MarathonList items={marathons.reading} unit="ch" valueKey="chapters" watchedKey="read" palette={palette} emptyLabel="No literature chapter totals tracked." />
            </Widget>

            <Widget index={14} title="Origin & Sync Source Flow" subtitle="Print origins and metadata source providers are reported separately; anime origin country is not tracked." className="span-5">
              <div className="d26-source-grid">
                <div>
                  <h3>Origins</h3>
                  {data?.origins?.items?.length ? data.origins.items.slice(0, 6).map((item) => (
                    <div className="d26-source-row" key={item.key}><span>{item.label}</span><b>{fmt(item.count)}</b></div>
                  )) : <div className="d26-empty">No origin metadata.</div>}
                  {data?.origins?.missing ? <div className="d26-note">{fmt(data.origins.missing)} print title(s) without an origin.</div> : null}
                </div>
                <div>
                  <h3>Sync sources</h3>
                  {data?.sourceProviders?.items?.length ? data.sourceProviders.items.slice(0, 6).map((item) => (
                    <div className="d26-source-row" key={item.key}><span>{item.label}</span><b>{fmt(item.count)}</b></div>
                  )) : <div className="d26-empty">No source-provider metadata.</div>}
                  {data?.sourceProviders?.missing ? <div className="d26-note">{fmt(data.sourceProviders.missing)} title(s) without a provider.</div> : null}
                </div>
              </div>
            </Widget>

            <Widget index={15} title="Rewatch Frequency" subtitle="Titles by recorded rewatch count." className="span-3">
              <Chart type="bar" data={rewatchChartData} options={rewatchOptions} height={240} />
            </Widget>

            <Widget index={16} title="Episode Runtime Spectrum" subtitle="Stored anime episode durations." className="span-4">
              {runtime?.total ? <Chart type="line" data={runtimeChartData} options={runtimeOptions} height={240} /> : <Unavailable>No anime duration metadata for the current selection.</Unavailable>}
            </Widget>

            <Widget index={17} title="Airing vs. Publication Lifecycle Dual Gauge" subtitle="Current status plus airing/publication metadata." className="span-5">
              <div className="d26-gauges">
                <SemiGauge
                  label="Anime lifecycle"
                  value={lifecycle?.animeFinished || 0}
                  total={(lifecycle?.animeFinished || 0) + (lifecycle?.animeAiring || 0)}
                  color="#06b6d4"
                  sub={`${fmt(lifecycle?.animeFinished)} finished · ${fmt(lifecycle?.animeAiring)} airing`}
                  palette={palette}
                />
                <SemiGauge
                  label="Print lifecycle"
                  value={lifecycle?.printCompleted || 0}
                  total={(lifecycle?.printCompleted || 0) + (lifecycle?.printOngoing || 0)}
                  color="#8b5cf6"
                  sub={`${fmt(lifecycle?.printCompleted)} completed · ${fmt(lifecycle?.printOngoing)} ongoing`}
                  palette={palette}
                />
              </div>
              <div className="d26-note">{lifecycle?.basis}</div>
            </Widget>

            <Widget index={18} title="Vault Activity & Sync Pulse Stream" subtitle="Recorded activity and a real 12-week cadence; no simulated events." className="span-7">
              <div className="d26-activity-layout">
                <div className="d26-activity-spark">
                  {activitySpark?.labels?.length ? <Chart type="line" data={{
                    labels: activitySpark.labels,
                    datasets: [{
                      label: "Recorded activity",
                      data: activitySpark.values,
                      borderColor: palette.accent,
                      backgroundColor: `${palette.accent}22`,
                      borderWidth: 2,
                      fill: true,
                      tension: 0.3,
                    }],
                  }} options={chartBase(palette, {
                    plugins: { legend: { display: false } },
                    scales: { x: { grid: { display: false }, ticks: { maxTicksLimit: 6 } }, y: { beginAtZero: true, grid: { color: palette.grid } } },
                  })} height={120} /> : <div className="d26-empty">No activity cadence data.</div>}
                </div>
                <ActivityFeed events={activityFeed} dateFormat={dateFormat} />
              </div>
            </Widget>

            <Widget index={19} title="Genre × Tier Correlation Bubble Matrix" subtitle="Volume vs average tier; bubble size reflects S+ titles." className="span-6">
              {genreTier.some((item) => Number.isFinite(item.avgTier)) ? <Chart type="bubble" data={genreTierChartData} options={genreTierOptions} height={270} /> : <Unavailable>No tiered genre data for the current selection.</Unavailable>}
            </Widget>

            <Widget index={20} title="Vault Completion Velocity & Backlog Burndown Simulator" subtitle="Projection from stored backlog totals and the selected pace; not measured activity." className="span-6">
              {burndown ? <Burndown burndown={burndown} palette={palette} /> : <Unavailable>No backlog data for the current selection.</Unavailable>}
            </Widget>

            <Widget index={21} title="Genre Co-Occurrence Network Constellation" subtitle="Pairwise genre co-occurrence; hover a node to isolate its synapses." className="span-5">
              {constellations.length ? <Constellation edges={constellations} genres={genres} palette={palette} motionAllowed={canAnimate} /> : <Unavailable>No genre co-occurrence data for the current selection.</Unavailable>}
            </Widget>

            <Widget index={22} title="Otaku Taste DNA & Pacing Radar Fingerprint" subtitle="Six derived ratios from the filtered collection; not a measured score." className="span-3">
              {dna?.scores?.length ? (
                <div className="d26-dna">
                  <div className="d26-dna-badge">{dna.archetype}</div>
                  <Chart type="radar" data={dnaChartData} options={dnaOptions} height={230} />
                  <div className="d26-note">{dna.note}</div>
                </div>
              ) : <Unavailable>No collection data for the current selection.</Unavailable>}
            </Widget>

            <Widget index={23} title="Decade & Era Momentum Stacked Bar" subtitle="Release decade by media category." className="span-4">
              <DecadeMomentum rows={decadeRows} palette={palette} excluded={data?.decadeExcluded || 0} />
            </Widget>

            <Widget index={24} title="Consumption Velocity Heatmap" subtitle="Recorded activity over the last 12 weeks; today is the current cell." className="span-4">
              {heatmap ? <VelocityHeatmap heatmap={heatmap} palette={palette} /> : <Unavailable>No activity heatmap data.</Unavailable>}
            </Widget>

            <Widget index={25} title="External Database Cross-Link Coverage Funnel" subtitle="Stored metadata coverage; missing IDs are not counted as coverage." className="span-4">
              <DbCoverage items={dbCoverage} palette={palette} />
            </Widget>

            <Widget index={26} title="Vault Tier & Binge ROI Frontier Scatter" subtitle="Commitment vs tier rank; bubble size reflects commitment." className="span-4">
              {roiTitles.length ? <Chart type="bubble" data={roiChartData} options={roiOptions} height={270} /> : <Unavailable>No tiered titles with progress totals for the current selection.</Unavailable>}
            </Widget>
          </main>

          <footer className="d26-footer">
            <span>AnimeVault Telemetry &amp; Analytics Hub</span>
            <span>Data source: local AnimeVault SQLite library · refreshed on collection changes</span>
            <span>{fmt(data.allCount)} entries in the full library · {fmt(kpis.total)} shown</span>
          </footer>
        </>
      )}
    </div>
  );
}

export default Dashboard26;