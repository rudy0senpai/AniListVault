import { useEffect, useRef } from "react";
import { localizedStatus, Pills, Section } from "./DetailPrimitives.jsx";
import "./bubble-detail.css";

export default function BubbleDetail({ item, onClose, t, bridge }) {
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
  const lit = item.mediaType !== "anime";
  const unit = item.unit === "chapters"
    ? t("chapters")
    : item.unit === "episodes"
      ? t("episodes")
      : lit ? t("chapters") : t("episodes");
  const progressLabel = total > 0
    ? `${progress} / ${total} ${unit}`
    : localizedStatus(item.status, t);
  const pct = total > 0 ? Math.min(100, (progress / total) * 100) : progress > 0 ? 100 : 0;
  const editRecord = () => {
    onClose();
    if (typeof bridge?.openRecord === "function") bridge.openRecord(String(item.id));
  };
  const openAniList = () => {
    if (!item.anilistId) return;
    window.open(`https://anilist.co/${lit ? "manga" : "anime"}/${item.anilistId}`, "_blank", "noopener,noreferrer");
  };

  return (
    <div className="av-scrim bubble-scrim" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <div className="bubble-detail" role="dialog" aria-modal="true" aria-label={item.title}>
        <span className="bd-tail" aria-hidden="true" />
        <div className="bd-shell">
          <header className="bd-top">
            <span className="bd-kicker">{t("LIBRARY DETAIL")}</span>
            <button ref={closeRef} type="button" className="bd-close" onClick={onClose} aria-label={t("Close")}>✕</button>
          </header>

          <div className="bd-body">
            <div className="bd-visual">
              <div className="bd-poster-wrap">
                {item.cover ? <img className="bd-poster" src={item.cover} alt="" loading="lazy" /> : <div className="bd-poster bd-placeholder">✧</div>}
                <span className="bd-poster-gloss" aria-hidden="true" />
              </div>
              <div className="bd-caption">{item.type}{item.year ? ` · ${item.year}` : ""}</div>
            </div>

            <div className="bd-info">
              <div className="bd-heading">
                <h2>{item.title}</h2>
                {item.nativeTitle && item.nativeTitle !== item.title && <p className="bd-native">{item.nativeTitle}</p>}
                <Pills item={item} t={t} />
                <p className="bd-synopsis">{item.synopsis || t("No synopsis available.")}</p>
              </div>

              <div className="bd-progress">
                <div className="bd-progress-head">
                  <span>{t("Progress")}</span>
                  <span>{progressLabel}</span>
                </div>
                <div
                  className="bd-progress-track"
                  role="progressbar"
                  aria-label={t("Progress")}
                  aria-valuemin={0}
                  aria-valuemax={total || Math.max(100, progress)}
                  aria-valuenow={total > 0 ? Math.min(progress, total) : progress}
                >
                  <i style={{ width: `${pct}%` }} />
                </div>
              </div>

              <div className="bd-sections">
                <Section
                  title="Personal"
                  t={t}
                  rows={[
                    ["Tier", item.tier],
                    ["Status", item.status],
                    ["Progress", progressLabel],
                    [lit ? "Rereads" : "Rewatches", item[lit ? "rereads" : "rewatches"]],
                    ["Favorite", item.favorite ? "Yes" : "No"],
                    ["Your rating", rating > 0 ? `${rating} / 10` : null],
                  ]}
                />
                <Section
                  title="Metadata"
                  t={t}
                  rows={[
                    ["Type", item.type],
                    [lit ? "Chapters" : "Episodes", item.total],
                    ["Volumes", item.volumes],
                    ["Duration", item.duration ? `${item.duration} ${t("min")}` : null],
                    ["Season", item.season],
                    ["Year", item.year],
                    ["Aired / Published", item.aired],
                    ["Genres", item.genres],
                    [lit ? "Authors" : "Studios", lit ? item.authors : item.studios],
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
            </div>
          </div>

          <footer className="bd-footer">
            <div className="bd-footer-summary">
              {item.tier ? `${item.tier} · ` : ""}{progressLabel}
            </div>
            <div className="bd-actions">
              {item.anilistId && <button type="button" className="bd-btn bd-btn--ghost" onClick={openAniList}>AniList</button>}
              <button type="button" className="bd-btn" onClick={editRecord}>{t("Edit record")}</button>
            </div>
          </footer>
        </div>
      </div>
    </div>
  );
}