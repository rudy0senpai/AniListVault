import { useMemo } from "react";
import { TierCrest } from "./GachaCard.jsx";
import {
  getArtGlyph,
  getMediaTypeIdentity,
  getTierCssVars,
  normalizeTierKey,
  TIER_ORDER,
  TIER_SPECS,
} from "./gachaCardSpec.mjs";
import "./gacha-dashboard.css";

const text = (value) => String(value ?? "").trim();

function completeOf(item) {
  const status = text(item?.status).toLowerCase();
  const progress = Number(item?.progress) || 0;
  const total = Number(item?.total) || 0;
  return status.includes("complete") || (total > 0 && progress >= total);
}

function isPlanned(item) {
  const status = text(item?.status).toLowerCase();
  return status.includes("plan");
}

function isDroppedOrHold(item) {
  const status = text(item?.status).toLowerCase();
  return status.includes("drop") || status.includes("hold") || status.includes("pause");
}

function countBy(items, predicate) {
  return items.filter(predicate).length;
}

function TierBars({ items, t }) {
  const counts = useMemo(() => {
    const result = Object.fromEntries(TIER_ORDER.map((tier) => [tier, 0]));
    for (const item of items) {
      const tier = normalizeTierKey(item?.tier);
      if (tier) result[tier] += 1;
    }
    return result;
  }, [items]);

  const max = Math.max(1, ...TIER_ORDER.map((tier) => counts[tier]));

  return (
    <div className="gvd-tiers">
      {TIER_ORDER.map((tier) => (
        <div className="gvd-tier-row" style={getTierCssVars(tier)}>
          <TierCrest tier={tier} />
          <div className="gvd-tier-body">
            <div className="gvd-tier-meta">
              <span>{t(tier)}</span>
              <span>{counts[tier]}</span>
            </div>
            <div className="gvd-track">
              <i style={{ width: `${(counts[tier] / max) * 100}%` }} />
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}

function Donut({ value, total, t }) {
  const pct = total > 0 ? Math.min(100, (value / total) * 100) : 0;
  const radius = 54;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (pct / 100) * circumference;
  return (
    <div className="gvd-donut-wrap">
      <svg className="gvd-donut" viewBox="0 0 140 140" role="img" aria-label={`${pct.toFixed(0)}% complete`}>
        <circle className="gvd-donut-track" cx="70" cy="70" r={radius} />
        <circle
          className="gvd-donut-value"
          cx="70"
          cy="70"
          r={radius}
          strokeDasharray={circumference}
          strokeDashoffset={offset}
        />
      </svg>
      <div className="gvd-donut-copy">
        <strong>{Math.round(pct)}%</strong>
        <span>{t("Completed")}</span>
      </div>
    </div>
  );
}

function MediaMix({ items, t }) {
  const media = useMemo(() => {
    const result = { anime: 0, manga: 0, manhwa: 0, manhua: 0 };
    for (const item of items) {
      const key = String(item?.mediaType || item?.category || "anime").toLowerCase();
      if (key in result) result[key] += 1;
    }
    return result;
  }, [items]);

  const total = Math.max(1, items.length);
  const labels = {
    anime: t("Anime"),
    manga: t("Manga"),
    manhwa: t("Manhwa"),
    manhua: t("Manhua"),
  };

  return (
    <div className="gvd-media">
      {Object.entries(media).map(([key, value]) => {
        const identity = getMediaTypeIdentity(key);
        return (
          <div className="gvd-media-row" key={key}>
            <span className="gvd-media-dot" style={{ "--h": identity.h }} />
            <span className="gvd-media-label">{labels[key]}</span>
            <span className="gvd-media-count">{value}</span>
            <div className="gvd-track gvd-track--media">
              <i style={{ width: `${(value / total) * 100}%`, "--h": identity.h }} />
            </div>
          </div>
        );
      })}
    </div>
  );
}

function StatusMix({ items, t }) {
  const completed = countBy(items, completeOf);
  const planned = countBy(items, isPlanned);
  const dropped = countBy(items, isDroppedOrHold);
  const active = Math.max(0, items.length - completed - planned - dropped);
  const rows = [
    { key: "active", label: t("In progress"), value: active },
    { key: "completed", label: t("Completed"), value: completed },
    { key: "planned", label: t("Plan to watch"), value: planned },
    { key: "dropped", label: t("Dropped / held"), value: dropped },
  ];
  const total = Math.max(1, items.length);
  return (
    <div className="gvd-status-list">
      {rows.map((row) => (
        <div className="gvd-status-row" key={row.key}>
          <span>{row.label}</span>
          <div className="gvd-track">
            <i style={{ width: `${(row.value / total) * 100}%` }} data-status={row.key} />
          </div>
          <b>{row.value}</b>
        </div>
      ))}
    </div>
  );
}

function Recent({ items, t, onOpenRecord }) {
  const recent = useMemo(() => [...items]
    .sort((a, b) => {
      const left = Date.parse(a?.updatedAt || a?.updated_at || a?.addedAt || a?.added_at || a?.createdAt || a?.created_at || 0) || 0;
      const right = Date.parse(b?.updatedAt || b?.updated_at || b?.addedAt || b?.added_at || b?.createdAt || b?.created_at || 0) || 0;
      return right - left;
    })
    .slice(0, 8), [items]);

  if (!recent.length) {
    return <div className="gvd-empty">{t("No recent activity yet.")}</div>;
  }

  return (
    <div className="gvd-recent">
      {recent.map((item) => {
        const identity = getMediaTypeIdentity(item.mediaType, item.mediaType);
        const tier = normalizeTierKey(item.tier);
        const total = Number(item.total) || 0;
        const progress = Number(item.progress) || 0;
        return (
          <button type="button" className="gvd-recent-row" key={item.id ?? item.record_id ?? `${item.title}-${progress}`} onClick={() => onOpenRecord?.(item.id ?? item.record_id)}>
            <span className="gvd-recent-art" style={{ "--h": identity.h }} data-g={getArtGlyph(item.title)}>
              {item.cover ? <img src={item.cover} alt="" loading="lazy" /> : getArtGlyph(item.title)}
            </span>
            <span className="gvd-recent-copy">
              <strong>{item.title || t("Untitled media")}</strong>
              <small>{identity.label}{item.year ? ` · ${item.year}` : ""}</small>
            </span>
            {tier && <span className="gvd-recent-tier" data-t={tier}>{tier}</span>}
            <span className="gvd-recent-progress">{total > 0 ? `${Math.min(progress, total)}/${total}` : "—"}</span>
          </button>
        );
      })}
    </div>
  );
}

export default function GachaDashboard({ items = [], t = (value) => value, onOpenRecord, onRecommendations }) {
  const stats = useMemo(() => ({
    total: items.length,
    completed: countBy(items, completeOf),
    favorites: countBy(items, (item) => Boolean(item?.favorite ?? item?.isFavorite ?? item?.is_favorite)),
    unranked: countBy(items, (item) => !normalizeTierKey(item?.tier)),
  }), [items]);

  const topTier = useMemo(() => {
    for (const tier of TIER_ORDER) {
      if (items.some((item) => normalizeTierKey(item?.tier) === tier)) return tier;
    }
    return "";
  }, [items]);

  const completed = useMemo(() => items.filter(completeOf).slice(0, 4), [items]);

  const byMedia = useMemo(() => {
    const keys = ["anime", "manga", "manhwa", "manhua"];
    return keys.map((key) => {
      const list = items.filter((item) => {
        const type = String(item?.mediaType || item?.category || "anime").toLowerCase();
        return type === key;
      });
      return { key, total: list.length, completed: list.filter(completeOf).length };
    }).filter((entry) => entry.total > 0);
  }, [items]);

  return (
    <div className="gvd-page">
      <header className="gvd-head">
        <div>
          <span className="gv-eyebrow">{t("COLLECTION ANALYTICS")}</span>
          <h1>{t("Collection analytics")}</h1>
          <p>{t("Tier distribution, completion and media mix for the collection in this vault.")}</p>
        </div>
        <div className="gvd-head-actions">
          <button type="button" className="gvd-btn" onClick={() => onRecommendations?.()}>{t("Recommendations")} ✧</button>
        </div>
      </header>

      <div className="gvd-kpis">
        <div className="gvd-kpi"><span>{t("Entries")}</span><strong>{stats.total}</strong><i /></div>
        <div className="gvd-kpi"><span>{t("Completed")}</span><strong>{stats.completed}</strong><i /></div>
        <div className="gvd-kpi"><span>{t("Favorites")}</span><strong>{stats.favorites}</strong><i /></div>
        <div className="gvd-kpi"><span>{t("Top tier")}</span><strong>{topTier || "—"}</strong><i /></div>
      </div>

      <div className="gvd-grid">
        <section className="gvd-panel gvd-panel--tiers">
          <header>
            <h2>{t("Tier distribution")}</h2>
            <span>{t("How the collection is ranked")}</span>
          </header>
          <TierBars items={items} t={t} />
        </section>

        <section className="gvd-panel gvd-panel--recent">
          <header>
            <h2>{t("Recent additions")}</h2>
            <span>{t("Latest entries in the vault")}</span>
          </header>
          <Recent items={items} t={t} onOpenRecord={onOpenRecord} />
        </section>

        <section className="gvd-panel gvd-panel--completion">
          <header>
            <h2>{t("Completion")}</h2>
            <span>{stats.completed} / {stats.total}</span>
          </header>
          <Donut value={stats.completed} total={stats.total} t={t} />
          <div className="gvd-completed">
            <span className="gvd-completed-label">{t("Recently completed")}</span>
            {completed.length === 0 ? <small>{t("Nothing completed yet.")}</small> : (
              <ul>
                {completed.map((item) => <li key={item.id ?? item.record_id ?? item.title}>{item.title}</li>)}
              </ul>
            )}
            {byMedia.length > 0 && (
              <div className="gvd-by-media">
                <span className="gvd-completed-label">{t("By media")}</span>
                {byMedia.map((entry) => (
                  <div className="gvd-media-line" key={entry.key}>
                    <span>{t(entry.key)}</span>
                    <i>{entry.completed}/{entry.total}</i>
                    <b><i style={{ width: `${entry.total > 0 ? (entry.completed / entry.total) * 100 : 0}%` }} /></b>
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>

        <section className="gvd-panel gvd-panel--media">
          <header>
            <h2>{t("Media mix")}</h2>
            <span>{t("Anime, manga, manhwa and manhua")}</span>
          </header>
          <MediaMix items={items} t={t} />
        </section>

        <section className="gvd-panel gvd-panel--status">
          <header>
            <h2>{t("Status mix")}</h2>
            <span>{t("Current collection states")}</span>
          </header>
          <StatusMix items={items} t={t} />
        </section>

        <section className="gvd-panel gvd-panel--tierkey">
          <header>
            <h2>{t("Tier key")}</h2>
            <span>{t("Crests and star counts")}</span>
          </header>
          <div className="gvd-tierkey">
            {TIER_ORDER.map((tier) => (
              <div className="gvd-tierkey-row" key={tier} style={getTierCssVars(tier)}>
                <TierCrest tier={tier} />
                <span>{t(tier)}</span>
                <i aria-label={`${TIER_SPECS[tier].stars} of 5 stars`}>{"★".repeat(TIER_SPECS[tier].stars)}</i>
              </div>
            ))}
          </div>
        </section>
      </div>
    </div>
  );
}