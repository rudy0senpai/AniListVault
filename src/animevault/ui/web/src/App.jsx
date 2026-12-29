import { useLibrary as useBridgeLibrary } from "./bridge.js";
import { useCallback, useEffect, useRef, useState } from "react";
import Dashboard from "./Dashboard.jsx";
import GachaVault from "./GachaVault.jsx";
import { isRtlLocale, useLocalization } from "./localization";
import GachaDetail from "./GachaDetail.jsx";
import BubbleDetail from "./BubbleDetail.jsx";
import { localizedStatus, Pills } from "./DetailPrimitives.jsx";
import {
  rarityClass,
  rarityEffectClass,
  rarityEmblem,
  rarityStyle,
} from "./rarityPresentation.js";

const DEFAULT_CARD_EFFECTS = {
  holographic: true,
  tierReveal: true,
  tierEvolution: true,
  sound: false,
};

const safeText = (value) => value === undefined || value === null ? "" : String(value);

function useSpecular(tilt = false) {
  const frameRef = useRef(0);
  const latestRef = useRef(null);

  useEffect(() => () => {
    if (frameRef.current) cancelAnimationFrame(frameRef.current);
    frameRef.current = 0;
  }, []);

  const apply = (el, x, y) => {
    const cardRect = el.getBoundingClientRect();
    const poster = el.querySelector(".av-poster-wrap");
    if (poster) {
      const posterRect = poster.getBoundingClientRect();
      const overPoster = x >= posterRect.left && x <= posterRect.right &&
        y >= posterRect.top && y <= posterRect.bottom &&
        posterRect.width > 0 && posterRect.height > 0;
      if (overPoster) {
        const px = ((x - posterRect.left) / posterRect.width) * 100;
        const py = ((y - posterRect.top) / posterRect.height) * 100;
        poster.style.setProperty("--poster-mx", `${px.toFixed(2)}%`);
        poster.style.setProperty("--poster-my", `${py.toFixed(2)}%`);
      } else {
        poster.style.removeProperty("--poster-mx");
        poster.style.removeProperty("--poster-my");
      }
    }
    if (tilt && cardRect.width && cardRect.height) {
      const px = (x - cardRect.left) / cardRect.width - 0.5;
      const py = (y - cardRect.top) / cardRect.height - 0.5;
      el.style.setProperty("--px", px.toFixed(3));
      el.style.setProperty("--py", py.toFixed(3));
      el.style.setProperty("--rx", `${(-py * 7).toFixed(2)}deg`);
      el.style.setProperty("--ry", `${(px * 9).toFixed(2)}deg`);
    }
  };

  const clear = (el) => {
    const poster = el.querySelector(".av-poster-wrap");
    if (poster) {
      poster.style.removeProperty("--poster-mx");
      poster.style.removeProperty("--poster-my");
    }
    ["--px", "--py", "--rx", "--ry"].forEach((key) => el.style.removeProperty(key));
  };

  return {
    onPointerMove(e) {
      if (e.pointerType === "touch") return;
      latestRef.current = { el: e.currentTarget, x: e.clientX, y: e.clientY };
      if (frameRef.current) return;
      frameRef.current = requestAnimationFrame(() => {
        frameRef.current = 0;
        const latest = latestRef.current;
        if (!latest) return;
        apply(latest.el, latest.x, latest.y);
      });
    },
    onPointerLeave(e) {
      if (frameRef.current) {
        cancelAnimationFrame(frameRef.current);
        frameRef.current = 0;
      }
      latestRef.current = null;
      clear(e.currentTarget);
    },
  };
}function Card({ item, bridge, onOpen, selectionMode, selected, onSelected, showProgress, t,
  cardEffects, motionAllowed, tierRevealId }) {
  const pointer = useSpecular(true);
  const pointerStartRef = useRef(null);
  const suppressClickRef = useRef(false);
  const holographic = cardEffects.holographic && motionAllowed;

  const handlePointerDown = (event) => {
    if (!event.isPrimary || event.button !== 0) return;
    if (event.target.closest?.("button, a, input, select, textarea, [role='switch']")) return;

    pointerStartRef.current = {
      x: event.clientX,
      y: event.clientY,
      pointerId: event.pointerId,
    };
    suppressClickRef.current = false;

    try {
      event.currentTarget.setPointerCapture(event.pointerId);
    } catch {
      // Pointer capture is optional; the click guard still works without it.
    }
  };

  const handlePointerMove = (event) => {
    if (holographic) pointer.onPointerMove(event);

    const start = pointerStartRef.current;
    if (!start || start.pointerId !== event.pointerId) return;

    const distance = Math.hypot(
      event.clientX - start.x,
      event.clientY - start.y,
    );

    if (distance > 8) suppressClickRef.current = true;
  };

  const handlePointerUp = (event) => {
    if (pointerStartRef.current?.pointerId === event.pointerId) {
      pointerStartRef.current = null;
    }
  };

  const handlePointerCancel = (event) => {
    if (!pointerStartRef.current || pointerStartRef.current.pointerId === event.pointerId) {
      pointerStartRef.current = null;
      suppressClickRef.current = true;
    }
  };

  const handleCardClick = (event) => {
    // Keyboard-generated activation has detail === 0 and remains unaffected.
    if (event.detail !== 0 && suppressClickRef.current) {
      suppressClickRef.current = false;
      return;
    }

    suppressClickRef.current = false;

    if (selectionMode) onSelected(item.id, !selected);
    else onOpen(item);
  };
  const handleCardContextMenu = (event) => {
    event.preventDefault();
    event.stopPropagation();
    bridge?.showMenu(item.id);
  };
  const total = Number.isFinite(Number(item.total)) && Number(item.total) > 0 ? Number(item.total) : null;
  const progress = Math.max(0, Number(item.progress) || 0);
  const percent = total ? Math.min(100, progress * 100 / total) : 0;
  const unit = item.unit === "chapters" ? "ch" : "ep";
  const summary = `${safeText(item.type)}${item.type ? " · " : ""}${total ? `${total} ${unit}` : `? ${unit}`}`;
  const genreValues = Array.isArray(item.genres)
    ? item.genres.filter(Boolean).map(String)
    : typeof item.genres === "string"
      ? item.genres.split(/[,;|]/).map((value) => value.trim()).filter(Boolean)
      : [];
  const classes = [
    "glass",
    "av-card",
    rarityClass(item.tier),
    rarityEffectClass(item.tier),
    holographic ? "av-card--holo" : "",
    cardEffects.holographic ? "av-card--foil" : "",
    !cardEffects.holographic ? "av-card--no-holo" : "",
    !motionAllowed ? "av-card--motion-reduced" : "",
    tierRevealId === item.id ? "is-tier-revealing" : "",
    selected ? "is-selected" : "",
  ].filter(Boolean).join(" ");
  return <article className="card-shell">
    <div className={classes} style={rarityStyle(item.tier)} data-record-id={item.id} role="button" tabIndex={0}
      aria-label={`${item.title}, ${localizedStatus(item.status, t)}, ${progress} of ${total ?? t("unknown")} ${t(item.unit || "episodes")}`}
      onClick={handleCardClick}
      onKeyDown={(e) => {
        if (e.target !== e.currentTarget && e.target.closest?.("button, a, input, select, textarea, [role='switch']")) return;
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          selectionMode ? onSelected(item.id, !selected) : onOpen(item);
        }
      }}
      onContextMenu={handleCardContextMenu}
      onPointerDown={handlePointerDown}
      onPointerMove={handlePointerMove}
      onPointerUp={handlePointerUp}
      onPointerCancel={handlePointerCancel}
      onPointerLeave={holographic ? pointer.onPointerLeave : undefined}>
      {selectionMode && <span className={`selection-mark${selected ? " checked" : ""}`}>{selected ? "✓" : ""}</span>}
      <div className="av-poster-wrap">
        {item.cover
          ? <img className="av-poster" src={item.cover} alt="" loading="lazy" onError={(e) => { e.currentTarget.style.display = "none"; }} />
          : <div className="av-poster av-placeholder" aria-hidden="true">✧        {item.tier && <span className={`av-poster-rank ${rarityClass(item.tier)} ${rarityEffectClass(item.tier)}`}
          style={rarityStyle(item.tier)} aria-label={`${t("Tier")}: ${item.tier}`}>
          <span className="av-poster-rank__emblem" aria-hidden="true">{rarityEmblem(item.tier)}</span>
          <span>{item.tier}</span>
        </span>}</div>}
        <span className="av-poster-holo" aria-hidden="true" />
      </div>
      <div className="av-body">
        <div className="av-title-row"><h3 className="av-title" title={item.title}>{item.title}</h3>
          {bridge && <button type="button" className="av-menu" aria-label={t("More options")} onClick={(e) => { e.stopPropagation(); bridge.showMenu(item.id); }}>⋮</button>}
        </div>
        <div className="av-meta">{summary}</div>
        {item.synopsis && <p className="av-card-synopsis">{item.synopsis}</p>}
        {genreValues.length > 0 && <div className="av-tags" aria-label={t("Genres")}>
          {genreValues.slice(0, 4).map((genre) => <span key={genre}>{genre}</span>)}
        </div>}
        {showProgress && <div className="av-progress"><span>{progress} / {total ?? "?"}</span>
          <span className={`av-bar${total ? "" : " indeterminate"}`} role="progressbar" aria-valuemin={0} aria-valuemax={total || undefined} aria-valuenow={total ? Math.min(progress, total) : undefined} aria-label={t("Progress")}>
            <i style={{ width: total ? `${percent}%` : `${progress ? 34 : 0}%` }} />
          </span>
        </div>}
        <Pills item={item} t={t} />
        <button type="button" className="av-card-cta"
          onClick={(e) => { e.stopPropagation(); onOpen(item); }}>
          {t("Open Details")}
        </button>
      </div>
    </div>
  </article>;
}

function playTierCue() {
  const AudioContextConstructor = window.AudioContext || window.webkitAudioContext;
  if (!AudioContextConstructor) return;
  try {
    const context = new AudioContextConstructor();
    const play = () => {
      const now = context.currentTime;
      const oscillator = context.createOscillator();
      const gain = context.createGain();
      oscillator.type = "triangle";
      oscillator.frequency.setValueAtTime(587.33, now);
      oscillator.frequency.exponentialRampToValueAtTime(783.99, now + 0.18);
      gain.gain.setValueAtTime(0.0001, now);
      gain.gain.exponentialRampToValueAtTime(0.045, now + 0.025);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.28);
      oscillator.connect(gain);
      gain.connect(context.destination);
      oscillator.onended = () => context.close();
      oscillator.start(now);
      oscillator.stop(now + 0.3);
    };
    if (context.state === "suspended") {
      context.resume().then(play).catch((error) => {
        console.warn("Tier sound could not be played:", error);
        context.close();
      });
    } else {
      play();
    }
  } catch (error) {
    console.warn("Tier sound could not be played:", error);
  }
}

function TierEvolution({ event, onClose, t }) {
  useEffect(() => {
    const handleKey = (keyEvent) => {
      if (keyEvent.key === "Escape") onClose();
    };
    document.addEventListener("keydown", handleKey);
    return () => document.removeEventListener("keydown", handleKey);
  }, [onClose]);

  const newTierStyle = rarityStyle(event.newTier);
  return <section className={`av-tier-evolution ${rarityClass(event.newTier)} ${rarityEffectClass(event.newTier)}`}
    style={newTierStyle} role="status" aria-live="polite">
    <div className="av-tier-evolution__crest" aria-hidden="true">
      <span>{event.newTier}</span>
    </div>
    <div className="av-tier-evolution__copy">
      <p className="av-tier-evolution__eyebrow">{event.oldTier ? t("TIER EVOLVED") : t("TIER REVEALED")}</p>
      <h2>{event.title}</h2>
      <p className="av-tier-evolution__rank">
        {event.oldTier ? `${event.oldTier}  →  ${event.newTier}` : t("New tier: {tier}", { tier: event.newTier })}
      </p>
    </div>
    <button type="button" className="av-tier-evolution__skip" onClick={onClose}>{t("Skip")}</button>
  </section>;
}

export default function App() {
  const { items, bridge, ready } = useBridgeLibrary();
  const [preferences, setPreferences] = useState(() => ({ view: "Grid", progress: true, confirmDelete: true, autoComplete: false, ...(window.AV_settings?.library || {}) }));
  const [experienceId, setExperienceId] = useState(() => window.AV_settings?.experienceId || "classic");
  const [appearance, setAppearance] = useState(() => window.AV_settings?.appearance || {});
  const [cardEffects, setCardEffects] = useState(() => ({
    ...DEFAULT_CARD_EFFECTS,
    ...(window.AV_settings?.cardEffects || {}),
  }));
  const [language, setLanguage] = useState(() => window.AV_settings?.language || "en");
  const [dateFormat, setDateFormat] = useState(() => window.AV_settings?.dateFormat || "DD/MM/YYYY");
  const [prefersReducedMotion, setPrefersReducedMotion] = useState(
    () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches || false,
  );
  const [tierRevealId, setTierRevealId] = useState(null);
  const [tierEvolution, setTierEvolution] = useState(null);
  const tierRevealTimer = useRef(null);
  const tierEvolutionTimer = useRef(null);
  const rtl = isRtlLocale(language);
  const t = useLocalization(bridge, language);
  const motionAllowed = appearance.animations !== false && appearance.reduce !== true && !prefersReducedMotion;
  const cardEffectsRef = useRef(cardEffects);
  const motionAllowedRef = useRef(motionAllowed);
  cardEffectsRef.current = cardEffects;
  motionAllowedRef.current = motionAllowed;
  const [page, setPage] = useState("library");
  const [open, setOpen] = useState(null);
  const [selectionMode, setSelectionMode] = useState(false);
  const [selected, setSelected] = useState(() => new Set());
  const onClose = useCallback(() => setOpen(null), []);
  useEffect(() => {
    if (!bridge) return undefined;
    const syncSelected = () => {
      if (typeof bridge.getSelectedIds !== "function") return;
      bridge.getSelectedIds((raw) => {
        try { setSelected(new Set(JSON.parse(raw || "[]"))); } catch { setSelected(new Set()); }
      });
    };
    const syncSelectionMode = (enabled) => {
      setSelectionMode(Boolean(enabled));
      if (enabled) syncSelected();
      else setSelected(new Set());
    };
    bridge.selectionChanged?.connect?.(syncSelected);
    bridge.selectionModeChanged?.connect?.(syncSelectionMode);
    bridge.getSelectionMode?.(syncSelectionMode);
    syncSelected();
    return () => {
      bridge.selectionChanged?.disconnect?.(syncSelected);
      bridge.selectionModeChanged?.disconnect?.(syncSelectionMode);
    };
  }, [bridge]);
  useEffect(() => {
    if (!bridge?.detailRequested?.connect) return undefined;
    const handleDetailRequest = (raw) => {
      const id = String(raw || "");
      const item = items.find((entry) => entry.id === id);
      if (item) setOpen(item);
    };
    bridge.detailRequested.connect(handleDetailRequest);
    return () => bridge.detailRequested.disconnect?.(handleDetailRequest);
  }, [bridge, items]);
  useEffect(() => {
    const showDashboard = () => setPage("dashboard");
    const showLibrary = () => setPage("library");
    window.addEventListener("animevault:dashboard", showDashboard);
    window.addEventListener("animevault:library", showLibrary);
    return () => {
      window.removeEventListener("animevault:dashboard", showDashboard);
      window.removeEventListener("animevault:library", showLibrary);
    };
  }, []);
  useEffect(() => {
    const apply = (event) => {
      const next = event.detail || {};
      if (next.experienceId === "classic" || next.experienceId === "gacha-vault") setExperienceId(next.experienceId);
      if (next.library) setPreferences((current) => ({ ...current, ...next.library }));
      if (next.appearance) setAppearance(next.appearance);
      if (next.cardEffects) {
        setCardEffects({ ...DEFAULT_CARD_EFFECTS, ...next.cardEffects });
      }
      if (next.language) setLanguage(next.language);
      if (next.dateFormat) setDateFormat(next.dateFormat);
    };
    window.addEventListener("animevault:settings-applied", apply);
    return () => window.removeEventListener("animevault:settings-applied", apply);
  }, []);
  useEffect(() => {
    const media = window.matchMedia?.("(prefers-reduced-motion: reduce)");
    if (!media) return undefined;
    const update = () => setPrefersReducedMotion(media.matches);
    if (media.addEventListener) media.addEventListener("change", update);
    else media.addListener?.(update);
    return () => {
      if (media.removeEventListener) media.removeEventListener("change", update);
      else media.removeListener?.(update);
    };
  }, []);
  useEffect(() => {
    if (!bridge?.tierEvolutionRequested?.connect) return undefined;
    const handleTierChange = (raw) => {
      let event;
      try {
        event = JSON.parse(raw || "{}");
      } catch (error) {
        console.error("Could not read the tier-change event:", error);
        return;
      }
      const effects = cardEffectsRef.current;
      if (!motionAllowedRef.current || !event.recordId || !event.newTier ||
          (!effects.tierReveal && !effects.tierEvolution)) return;
      if (effects.tierReveal) {
        setTierRevealId(event.recordId);
        clearTimeout(tierRevealTimer.current);
        tierRevealTimer.current = setTimeout(() => setTierRevealId(null), 1100);
      }
      if (effects.tierEvolution) {
        setTierEvolution(event);
        clearTimeout(tierEvolutionTimer.current);
        tierEvolutionTimer.current = setTimeout(() => setTierEvolution(null), 2600);
      }
      if (effects.sound) playTierCue();
    };
    bridge.tierEvolutionRequested.connect(handleTierChange);
    return () => {
      bridge.tierEvolutionRequested.disconnect?.(handleTierChange);
      clearTimeout(tierRevealTimer.current);
      clearTimeout(tierEvolutionTimer.current);
    };
  }, [bridge]);
  useEffect(() => {
    if (!motionAllowed || !cardEffects.tierReveal) {
      clearTimeout(tierRevealTimer.current);
      setTierRevealId(null);
    }
    if (!motionAllowed || !cardEffects.tierEvolution) {
      clearTimeout(tierEvolutionTimer.current);
      setTierEvolution(null);
    }
  }, [cardEffects.tierEvolution, cardEffects.tierReveal, motionAllowed]);
  const dismissTierEvolution = useCallback(() => {
    clearTimeout(tierEvolutionTimer.current);
    setTierEvolution(null);
  }, []);
  useEffect(() => {
    document.documentElement.lang = language;
    document.documentElement.dir = rtl ? "rtl" : "ltr";
  }, [language, rtl]);
  const select = useCallback((id, value) => {
    setSelected((before) => { const next = new Set(before); value ? next.add(id) : next.delete(id); return next; });
    bridge?.setSelected(id, value);
  }, [bridge]);
  const toggleSelectionMode = () => {
    const next = !selectionMode; setSelectionMode(next); setSelected(new Set()); bridge?.setSelectionMode(next);
  };
  const selectAll = () => {
    const ids = items.map((item) => item.id);
    setSelected(new Set(ids));
    bridge?.setSelectedMany(JSON.stringify(ids), true);
  };
  const clearSelection = () => {
    setSelected(new Set());
    bridge?.clearSelected();
  };

  if (experienceId === "gacha-vault") return <div className="av-experience-gacha" lang={language} dir={rtl ? "rtl" : "ltr"}>
    <GachaVault items={items} bridge={bridge} ready={ready} onOpen={setOpen}
          page={page} onPageChange={setPage} t={t} language={language} dateFormat={dateFormat}
          showProgress={preferences.progress !== false} cardEffects={cardEffects}
          motionAllowed={motionAllowed} tierRevealId={tierRevealId}
          view={preferences.view || "Grid"} />
          {open && <GachaDetail item={open} onClose={onClose} t={t} bridge={bridge} />}
    {tierEvolution && <TierEvolution event={tierEvolution} onClose={dismissTierEvolution} t={t} />}
  </div>;

  if (page === "dashboard") return <>
    <Dashboard api={bridge} t={t} dateFormat={dateFormat} locale={language}
          onBack={() => setPage("library")}
          onRecommendations={() => bridge?.openRecommendations()}
          onOpenRecord={(id) => {
            const item = items.find((entry) => entry.id === String(id));
            if (item) setOpen(item);
          }}
          motionAllowed={motionAllowed} />
    {open && <BubbleDetail item={open} onClose={onClose} t={t} bridge={bridge} />}
    {tierEvolution && <TierEvolution event={tierEvolution} onClose={dismissTierEvolution} t={t} />}
  </>;
  return <main className="av-app" dir={rtl ? "rtl" : "ltr"}>
    <div className="av-toolbar"><div><div className="eyebrow">{t("YOUR COLLECTION")}</div><h1>{t("Library")}</h1><p>{items.length} {t("titles")} · {t("ordered and filtered by AnimeVault")}</p></div>
      <div>{bridge && <><button className="select-button" onClick={() => setPage("dashboard")}>{t("Dashboard")}</button> <button className={`select-button${selectionMode ? " active" : ""}`} onClick={toggleSelectionMode}>{selectionMode ? `✓ ${t("Selecting")}` : t("Select")}</button></>}</div></div>
    {!ready ? <div className="empty-state">{t("Loading library…")}</div> : items.length ? <div className={`av-grid av-grid--${String(preferences.view || "Grid").toLowerCase()}`}>
      {items.map((item) => <Card key={item.id} item={item} bridge={bridge} onOpen={setOpen} selectionMode={selectionMode} selected={selected.has(item.id)} onSelected={select} showProgress={preferences.progress !== false} t={t} cardEffects={cardEffects} motionAllowed={motionAllowed} tierRevealId={tierRevealId} />)}
    </div> : <div className="empty-state">{t("No titles match the current library filters.")}</div>}
    {selectionMode && <div className="selection-toolbar" role="toolbar" aria-label={t("Bulk selection actions")}>
      <span>{t("Selected")}: {selected.size}</span>
      <button className="select-button" onClick={selectAll} disabled={!items.length}>{t("Select All")}</button>
      <button className="select-button" onClick={clearSelection} disabled={!selected.size}>{t("Clear Selection")}</button>
      <button className="select-button" onClick={() => bridge?.menuAction("bulk_edit")} disabled={!selected.size}>{t("Bulk Edit")}</button>
      <button className="select-button" onClick={() => bridge?.menuAction("delete_selected")} disabled={!selected.size}>{t("Delete Selected")}</button>
      <button className="select-button" onClick={toggleSelectionMode}>{t("Cancel Selection")}</button>
    </div>}
    {open && <BubbleDetail item={open} onClose={onClose} t={t} bridge={bridge} />}
    {tierEvolution && <TierEvolution event={tierEvolution} onClose={dismissTierEvolution} t={t} />}
  </main>;
}
