import { useEffect, useRef } from "react";
import {
  HoloFoil,
  TierCrest,
  TierStarRating,
} from "./GachaCard.jsx";
import {
  formatCollectionNumber,
  getArtGlyph,
  getMediaTypeIdentity,
  getTierCssVars,
  normalizeTierKey,
} from "./gachaCardSpec.mjs";
import "./gacha-detail.css";

const text = (value) => String(value ?? "").trim();

const STATUS_LABELS = {
  "plan to watch": "Plan to Watch",
  "plan to read": "Plan to Read",
  watching: "Watching",
  reading: "Reading",
  completed: "Completed",
  "on hold": "On Hold",
  hold: "On Hold",
  dropped: "Dropped",
  rewatching: "Rewatching",
  rereading: "Rereading",
};

function localizedStatus(status, t) {
  const key = String(status || "").trim().toLowerCase().replaceAll("_", " ");
  return t(STATUS_LABELS[key] || status || "—");
}

function Section({ title, rows, t }) {
  const visible = rows.filter(
    ([, value]) => value !== undefined && value !== null && value !== "" && !(Array.isArray(value) && !value.length),
  );
  if (!visible.length) return null;
  return (
    <section className="gvd-section">
      <h3>{t(title)}</h3>
      <dl>
        {visible.map(([key, value]) => (
          <div className="gvd-row" key={key}>
            <dt>{t(key)}</dt>
            <dd>{Array.isArray(value) ? value.join(", ") : String(value)}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

function GachaDetailCard({ item, t }) {
  const tier = normalizeTierKey(item.tier);
  const media = getMediaTypeIdentity(item.mediaType, item.mediaType);
  const total = Number(item.total) || 0;
  const progress = Math.max(0, Number(item.progress) || 0);
  const pct = total > 0 ? Math.min(100, (progress / total) * 100) : progress > 0 ? 100 : 0;
  const cover = item.cover || item.poster || item.posterUrl || item.poster_url || "";
  const unit = item.unit === "chapters"
    ? t("chapters")
    : item.unit === "episodes"
      ? t("episodes")
      : media.label === "ANIME" ? t("episodes") : t("chapters");

  return (
    <div className="gvd-card" data-t={tier} style={getTierCssVars(tier)}>
      <div className="gvc-face gvc-front gvd-face">
        <div className="gvc-win">
          <div
            className={`gvc-art${cover ? "" : " gvc-art--empty"}`}
            style={{ "--h": media.h }}
            data-g={getArtGlyph(item.title)}
          >
            {cover && <img src={cover} alt="" loading="lazy" draggable="false" />}
            <span className="gvc-art-tint" aria-hidden="true" />
          </div>
          <span className="gvc-chip" style={{ "--h": media.h }}>{media.label}</span>
          {item.favorite && <span className="gvc-fav" aria-label={t("Favorite")}>♥</span>}
        </div>

        <TierCrest tier={tier} />

        <div className="gvc-plate gvd-plate">
          <h3 title={item.title}>{item.title || t("Untitled media")}</h3>
          <div className="gvc-meta">
            <span>{media.label}{item.year ? ` · ${item.year}` : ""}</span>
            <span>{total > 0 ? `${progress} / ${total} ${unit}` : localizedStatus(item.status, t)}</span>
          </div>
          <div
            className="gvc-bar"
            role="progressbar"
            aria-label={`${t("Progress")}: ${item.title}`}
            aria-valuemin={0}
            aria-valuemax={total || Math.max(100, progress)}
            aria-valuenow={total > 0 ? Math.min(progress, total) : progress}
          >
            <i style={{ width: `${pct}%` }} />
          </div>
          <div className="gvc-plate-foot">
            <TierStarRating tier={tier} />
            <span className="gvc-no">{formatCollectionNumber(item)}</span>
          </div>
        </div>

        <HoloFoil />
      </div>
    </div>
  );
}

export default function GachaDetail({ item, onClose, t, bridge }) {
  const closeRef = useRef(null);

  useEffect(() => {
    const handleKey = (event) => {
      if (event.key === "Escape") {
        event.preventDefault();
        onClose();
      }
    };
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    closeRef.current?.focus();
    document.addEventListener("keydown", handleKey);
    return () => {
      document.removeEventListener("keydown", handleKey);
      document.body.style.overflow = previousOverflow;
    };
  }, [onClose]);

  const total = Number(item.total) || 0;
  const progress = Math.max(0, Number(item.progress) || 0);
  const rating = Number(item.rating) || 0;
  const media = getMediaTypeIdentity(item.mediaType, item.mediaType);
  const isLiterature = media.label !== "ANIME";
  const unit = item.unit === "chapters"
    ? t("chapters")
    : item.unit === "episodes"
      ? t("episodes")
      : isLiterature ? t("chapters") : t("episodes");
  const progressLabel = total > 0
    ? `${progress} / ${total} ${unit}`
    : localizedStatus(item.status, t);

  const editRecord = () => {
    onClose();
    if (typeof bridge?.openRecord === "function") bridge.openRecord(String(item.id));
  };

  const openAniList = () => {
    if (item.anilistId) window.open(`https://anilist.co/${isLiterature ? "manga" : "anime"}/${item.anilistId}`, "_blank", "noopener,noreferrer");
  };

  return (
    <div
      className="gvd-scrim"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div className="gvd-dialog" role="dialog" aria-modal="true" aria-label={item.title || t("Untitled media")}>
        <header className="gvd-bar">
          <span className="gvd-eyebrow">{t("COLLECTION DETAIL")}</span>
          <div className="gvd-bar-actions">
            <button type="button" className="gvd-icon" ref={closeRef} onClick={onClose} aria-label={t("Close")}>✕</button>
          </div>
        </header>

        <div className="gvd-body">
          <GachaDetailCard item={item} t={t} />

          <div className="gvd-info">
            <div className="gvd-heading">
              <span className="gvc-chip gvd-chip" style={{ "--h": media.h }}>{media.label}</span>
              <h2>{item.title || t("Untitled media")}</h2>
              {item.nativeTitle && item.nativeTitle !== item.title && <p className="gvd-native">{item.nativeTitle}</p>}
              <div className="gvd-badges">
                <span className="gvd-tier">{normalizedTierLabel(item.tier, t)}</span>
                <span className={`gvd-status gvd-status--${slug(item.status)}`}>{localizedStatus(item.status, t)}</span>
                {item.favorite && <span className="gvd-fav">♥ {t("Favorite")}</span>}
                {rating > 0 && <span className="gvd-rating">★ {rating}/10</span>}
              </div>
              <p className="gvd-synopsis">{item.synopsis || t("No synopsis available.")}</p>
            </div>

            <div className="gvd-progress">
              <div className="gvd-progress-head">
                <span>{t("Progress")}</span>
                <span>{progressLabel}</span>
              </div>
              <div
                className="gvd-progress-track"
                role="progressbar"
                aria-label={t("Progress")}
                aria-valuemin={0}
                aria-valuemax={total || Math.max(100, progress)}
                aria-valuenow={total > 0 ? Math.min(progress, total) : progress}
              >
                <i style={{ width: `${total > 0 ? Math.min(100, (progress / total) * 100) : progress > 0 ? 100 : 0}%` }} />
              </div>
            </div>

            <div className="gvd-sections">
              <Section
                title="Personal"
                t={t}
                rows={[
                  ["Tier", item.tier],
                  ["Status", item.status],
                  ["Progress", progressLabel],
                  [isLiterature ? "Rewatches" : "Rereads", item[isLiterature ? "rereads" : "rewatches"]],
                  ["Favorite", item.favorite ? "Yes" : "No"],
                  ["Your rating", rating > 0 ? `${rating} / 10` : "—"],
                ]}
              />
              <Section
                title="Metadata"
                t={t}
                rows={[
                  ["Type", item.type],
                  [isLiterature ? "Chapters" : "Episodes", item.total],
                  ["Volumes", item.volumes],
                  ["Duration", item.duration ? `${item.duration} ${t("min")}` : null],
                  ["Season", item.season],
                  ["Year", item.year],
                  ["Aired / Published", item.aired],
                  ["Genres", item.genres],
                  [isLiterature ? "Authors" : "Studios", isLiterature ? item.authors : item.studios],
                  ["Serialization", item.serialization],
                ]}
              />
              <Section
                title="Provider IDs"
                t={t}
                rows={[
                  ["AniList", item.anilistId],
                  ["MAL / Jikan", item.malId],
                  ["Source", item.source],
                  ["Fetched", item.fetchedAt],
                ]}
              />
            </div>

            <div className="gvd-actions">
              <button type="button" className="gvd-btn gvd-btn--go" onClick={editRecord}>
                {t("Edit record")}
              </button>
              {openAniList && <button type="button" className="gvd-btn" onClick={openAniList}>{t("Open on AniList")} ↗</button>}
              <span className="gvd-hint">{t("Favorites, ratings, progress and status are edited in the record editor.")}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function normalizedTierLabel(tier, t) {
  const key = normalizeTierKey(tier);
  return key ? t(key) : t("Unranked");
}

function slug(value) {
  return String(value || "").trim().toLowerCase().replace(/[^a-z]+/g, "-").replace(/^-|-$/g, "") || "none";
}