import { useCallback, useEffect, useRef, useState } from "react";
import "./gacha-cards.css";
import "./gacha-rec.css";

const text = (value) => String(value ?? "").trim();

const MEDIA_HUES = { anime: 265, manga: 338, manhwa: 196, manhua: 28 };

function mediaHue(type) {
  return MEDIA_HUES[String(type || "").toLowerCase()] ?? 265;
}

function RecommendationCrest() {
  return (
    <div className="gvc-crest l1" data-t="" aria-label="Recommendation crest" title="Recommendation">
      <span className="gvc-hex" />
      <em>R</em>
    </div>
  );
}

export function GachaRecCard({ it, onAct, onOpen, api }) {
  const cardRef = useRef(null);
  const [imgSrc, setImgSrc] = useState(it.img || it.imgFallback || "");
  const [imgState, setImgState] = useState(it.img || it.imgFallback ? "loading" : "error");
  const triedFallback = useRef(false);
  const triedBridge = useRef(false);

  useEffect(() => {
    const next = it.img || it.imgFallback || "";
    setImgSrc(next);
    setImgState(next ? "loading" : "error");
    triedFallback.current = false;
    triedBridge.current = false;
  }, [it.id, it.img, it.imgFallback, it.posterResolved]);

  useEffect(() => {
    if (!imgSrc && api?.resolvePoster && !it.posterResolved && !triedBridge.current) {
      triedBridge.current = true;
      setImgState("loading");
      api.resolvePoster(it.id);
    }
  }, [api, imgSrc, it.id, it.posterResolved]);

  const handleImgError = () => {
    if (!triedFallback.current && it.imgFallback && imgSrc !== it.imgFallback) {
      triedFallback.current = true;
      setImgSrc(it.imgFallback);
      setImgState("loading");
      return;
    }
    if (!triedBridge.current && api?.resolvePoster && !it.posterResolved) {
      triedBridge.current = true;
      setImgState("loading");
      api.resolvePoster(it.id);
      return;
    }
    setImgState("error");
  };

  const handlePointerMove = useCallback((event) => {
    const el = cardRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const x = (event.clientX - rect.left) / rect.width;
    const y = (event.clientY - rect.top) / rect.height;
    el.style.setProperty("--ry", `${((x - 0.5) * 10).toFixed(2)}deg`);
    el.style.setProperty("--rx", `${((0.5 - y) * 8).toFixed(2)}deg`);
    el.style.setProperty("--mx", `${(x * 100).toFixed(1)}%`);
    el.style.setProperty("--my", `${(y * 100).toFixed(1)}%`);
  }, []);

  const handlePointerLeave = useCallback(() => {
    const el = cardRef.current;
    if (!el) return;
    el.style.setProperty("--rx", "0deg");
    el.style.setProperty("--ry", "0deg");
  }, []);

  const hue = mediaHue(it.type);
  const match = Math.max(0, Math.min(100, Number(it.match) || 0));
  const meta = [
    it.type,
    it.episodes ? `${it.episodes} ep` : null,
    it.year,
    it.score ? `★ ${Number(it.score).toFixed(1)}` : null,
  ].filter(Boolean).join(" · ");

  return (
    <article
      ref={cardRef}
      className="gvc-card grc-card"
      data-t=""
      onPointerMove={handlePointerMove}
      onPointerLeave={handlePointerLeave}
      aria-label={`${it.title}. ${it.type}. Match ${match} percent.`}
    >
      <div className="gvc-tilt">
        <div className="gvc-inner">
          <div className="gvc-face gvc-front">
            <div className="gvc-win">
              <div
                className={`gvc-art${imgSrc && imgState !== "error" ? "" : " gvc-art--empty"}`}
                style={{ "--h": hue }}
                data-g={text(it.title).charAt(0).toUpperCase() || "R"}
              >
                {imgSrc && imgState !== "error" && (
                  <img
                    src={imgSrc}
                    alt=""
                    loading="lazy"
                    decoding="async"
                    referrerPolicy="no-referrer"
                    className={imgState === "loaded" ? "is-loaded" : ""}
                    onLoad={() => setImgState("loaded")}
                    onError={handleImgError}
                  />
                )}
                <span className="gvc-art-tint" aria-hidden="true" />
              </div>
              <span className="gvc-chip" style={{ "--h": hue }}>{text(it.type).toUpperCase()}</span>
              <span className="grc-match">{match}%</span>
            </div>

            <RecommendationCrest />

            <div className="gvc-plate grc-plate">
              <h3>{it.title}</h3>
              <div className="gvc-meta">
                <span>{meta}</span>
              </div>
              <div className="grc-match-row">
                <span>Match</span>
                <div className="gvc-bar grc-match-bar" role="progressbar" aria-label={`Match ${match}%`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={match}>
                  <i style={{ width: `${match}%` }} />
                </div>
                <b>{match}%</b>
              </div>
              {!!it.tags?.length && <div className="grc-tags">{it.tags.slice(0, 3).map((tag) => <span key={tag}>{tag}</span>)}</div>}
              {!!it.reasons?.length && <ul className="grc-why">{it.reasons.slice(0, 2).map((reason) => <li key={reason}>{reason}</li>)}</ul>}
              <div className="grc-actions">
                <button type="button" className="grc-go" onClick={() => onAct("add", it.id)}>＋ Plan to watch</button>
                <button type="button" onClick={() => onAct("like", it.id)} title="More like this" aria-label="More like this">♥</button>
                <button type="button" onClick={() => onAct("dislike", it.id)} title="Not for me" aria-label="Not for me">⊘</button>
                <button type="button" onClick={() => onAct("hide", it.id)} title="Hide" aria-label="Hide">✕</button>
                <button type="button" onClick={() => onOpen(it.url)} title="Open on AniList" aria-label="Open on AniList">↗</button>
              </div>
            </div>

            <div className="gvc-holo" aria-hidden="true" />
          </div>
        </div>
      </div>
      <div className="gvc-ring" aria-hidden="true" />
    </article>
  );
}

export { RecommendationCrest };