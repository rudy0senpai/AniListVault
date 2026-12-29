import { memo, useCallback, useEffect, useRef, useState } from "react";
import {
  formatCollectionNumber,
  getArtGlyph,
  getMediaTypeIdentity,
  getTierSpec,
  isNewEntry,
  normalizeTierKey,
} from "./gachaCardSpec.mjs";
import "./gacha-cards.css";

const text = (value) => String(value ?? "").trim();

export function TierCrest({ tier }) {
  const key = normalizeTierKey(tier);
    if (!key) return null;
    const lenClass = key.length >= 3 ? "l3" : key.length === 2 ? "l2" : "";
    return (
      <div className={`gvc-crest${lenClass ? ` ${lenClass}` : ""}`} data-t={key} aria-hidden="true">
        <span className="gvc-hex" />
        <em>{key}</em>
      </div>
    );
}

export function TierStarRating({ tier }) {
  const { stars } = getTierSpec(tier);
  return (
    <span className="gvc-stars" aria-label={`${stars} of 5 stars`}>
      {"★".repeat(stars)}
      {stars < 5 && <s>{"★".repeat(5 - stars)}</s>}
    </span>
  );
}

export function HoloFoil() {
  return <div className="gvc-holo" aria-hidden="true" />;
}

export function GachaCardBack() {
  return (
    <div className="gvc-face gvc-back" aria-hidden="true">
      <b>AV</b>
      <i>ANIMEVAULT</i>
    </div>
  );
}

export function GachaCardFront({
  item,
  index,
  category,
  cover,
  tierKey,
  completed,
  showProgress,
  holographic,
  selectionMode,
  selected,
  t,
  onSelect,
  onMenu,
}) {
  const [imgFailed, setImgFailed] = useState(false);
  useEffect(() => {
    setImgFailed(false);
  }, [cover]);

  const title = text(item.title) || t("Untitled media");
  const mediaType = text(item.mediaType) || text(item.media_type) || category;
  const typeIdentity = getMediaTypeIdentity(mediaType, category);
  const glyph = getArtGlyph(title);
  const hasPoster = Boolean(cover) && !imgFailed;
  const fav = Boolean(item.favorite ?? item.isFavorite ?? item.is_favorite);
  const isNew = isNewEntry(item);

  const progress = Number(item.progress) || 0;
  const total = Number(item.total) || 0;
  const pct = total > 0 ? Math.min(100, Math.max(0, (progress / total) * 100)) : progress > 0 ? 100 : 0;

  const format = text(item.type) || typeIdentity.label;
  const year = text(item.year);
  const fmtText = year ? `${t(format)} · ${year}` : t(format);
  const progText = total > 0
    ? `${progress} / ${total}`
    : completed
      ? t("Completed")
      : text(item.status) || t("Untracked");
  const collectionNo = formatCollectionNumber(item, index);

  return (
    <div className="gvc-face gvc-front">
      {isNew && <div className="gvc-new">{t("NEW")}</div>}
      <div className="gvc-win">
        <div
          className={`gvc-art${hasPoster ? "" : " gvc-art--empty"}`}
          style={{ "--h": typeIdentity.h }}
          data-g={glyph}
        >
          {hasPoster && (
            <img
              src={cover}
              alt=""
              loading="lazy"
              draggable="false"
              onError={() => setImgFailed(true)}
            />
          )}
          <span className="gvc-art-tint" aria-hidden="true" />
        </div>
        <span className="gvc-chip" style={{ "--h": typeIdentity.h }}>{typeIdentity.label}</span>
        {fav && <span className="gvc-fav" title={t("Favorite")} aria-label={t("Favorite")}>♥</span>}
        {completed && <span className="gvc-complete-chip" title={t("Completed")}>✓ {t("Completed")}</span>}
      </div>

      <TierCrest tier={tierKey} />

      <div className="gvc-plate">
        <h3 title={title}>{title}</h3>
        <div className="gvc-meta">
          <span>{fmtText}</span>
          <span>{progText}</span>
        </div>
        {showProgress && (
          <div
            className="gvc-bar"
            role="progressbar"
            aria-label={`${t("Progress")}: ${title}`}
            aria-valuemin={0}
            aria-valuemax={total || Math.max(100, progress)}
            aria-valuenow={total > 0 ? Math.min(progress, total) : progress}
          >
            <i style={{ width: `${pct}%` }} />
          </div>
        )}
        <div className="gvc-plate-foot">
          <TierStarRating tier={tierKey} />
          <span className="gvc-no">{collectionNo}</span>
        </div>
      </div>

      {holographic && <HoloFoil />}

      {selectionMode && (
        <button
          type="button"
          className="gvc-card-select"
          aria-label={`${selected ? t("Deselect") : t("Select")} ${title}`}
          aria-pressed={selected}
          onClick={(event) => {
            event.stopPropagation();
            onSelect();
          }}
        >
          {selected ? "✓" : "＋"}
        </button>
      )}
      <button
        type="button"
        className="gvc-card-menu"
        aria-label={`${t("Actions for")} ${title}`}
        onClick={(event) => {
          event.stopPropagation();
          onMenu();
        }}
      >
        •••
      </button>
    </div>
  );
}

export const GachaCard = memo(function GachaCard({
  item,
  index,
  category,
  cover,
  completed,
  flipped,
  revealing,
  selected,
  selectionMode,
  showProgress,
  cardEffects,
    motionAllowed = true,
    view = "Grid",
    t,
    onToggleFlip,
    onOpen,
    onSelect,
    onMenu,
    onEdit,
  }) {
    const cardRef = useRef(null);
    const tierKey = normalizeTierKey(item?.tier);
    const title = text(item?.title) || t("Untitled media");
    const fav = Boolean(item?.favorite ?? item?.isFavorite ?? item?.is_favorite);
    const holographic = cardEffects?.holographic !== false;
    const isFlatView = view !== "Grid";
    const isFlipped = isFlatView ? false : flipped;

    const handlePointerMove = useCallback((event) => {
      if (!motionAllowed || isFlatView) return;
      const el = cardRef.current;
      if (!el) return;
      const r = el.getBoundingClientRect();
      if (!r.width || !r.height) return;
      const x = (event.clientX - r.left) / r.width;
      const y = (event.clientY - r.top) / r.height;
      el.style.setProperty("--ry", `${((x - 0.5) * 18).toFixed(2)}deg`);
      el.style.setProperty("--rx", `${((0.5 - y) * 14).toFixed(2)}deg`);
      el.style.setProperty("--mx", `${(x * 100).toFixed(1)}%`);
      el.style.setProperty("--my", `${(y * 100).toFixed(1)}%`);
    }, [motionAllowed, isFlatView]);

  const handlePointerLeave = useCallback(() => {
    const el = cardRef.current;
    if (!el) return;
    el.style.setProperty("--rx", "0deg");
    el.style.setProperty("--ry", "0deg");
  }, []);

  const handleKeyDown = useCallback((event) => {
    if (event.target instanceof Element && event.target.closest("button")) return;
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      onToggleFlip();
    }
  }, [onToggleFlip]);

  const handleContextMenu = useCallback((event) => {
    event.preventDefault();
    onMenu();
  }, [onMenu]);

  return (
    <article
      ref={cardRef}
      className={`gvc-card${isFlipped ? " up" : ""}${isFlatView ? "" : (revealing ? " is-revealing" : "")}${selected ? " is-selected" : ""}${fav ? " has-fav" : ""}`}
            data-t={tierKey}
            data-view={String(view).toLowerCase()}
            tabIndex={0}
            role="button"
            aria-pressed={isFlatView ? undefined : flipped}
            aria-label={`${title}${tierKey ? `, tier ${tierKey}` : ""}. ${isFlatView ? t("Activate to open details") : t("Activate to flip")}`}
      onClick={onToggleFlip}
      onKeyDown={handleKeyDown}
      onPointerMove={handlePointerMove}
      onPointerLeave={handlePointerLeave}
      onContextMenu={handleContextMenu}
    >
      <div className="gvc-tilt">
        <div className="gvc-inner">
          <GachaCardBack />
          <GachaCardFront
            item={item}
            index={index}
            category={category}
            cover={cover}
            tierKey={tierKey}
            completed={completed}
            showProgress={showProgress}
            holographic={holographic}
            selectionMode={selectionMode}
            selected={selected}
            t={t}
            onSelect={onSelect}
            onMenu={onMenu}
          />
        </div>
        <div className="gvc-ring" aria-hidden="true" />
      </div>
      <div className="gvc-card-actions">
        <button
          type="button"
          className="gvc-card-open"
          aria-label={`${t("Open detail")} ${title}`}
          onClick={(event) => {
            event.stopPropagation();
            selectionMode ? onSelect() : onOpen();
          }}
          onKeyDown={(event) => event.stopPropagation()}
        >
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M2 12s3.6-6 10-6 10 6 10 6-3.6 6-10 6S2 12 2 12Z" />
            <circle cx="12" cy="12" r="3" />
          </svg>
        </button>
        {!selectionMode && (
          <button
            type="button"
            className="gvc-card-edit"
            aria-label={`${t("Edit")} ${title}`}
            onClick={(event) => {
              event.stopPropagation();
              onEdit();
            }}
            onKeyDown={(event) => event.stopPropagation()}
          >
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M4 20h4L18 10l-4-4L4 16v4Z" />
              <path d="m14 6 4 4" />
            </svg>
          </button>
        )}
      </div>
    </article>
  );
});
