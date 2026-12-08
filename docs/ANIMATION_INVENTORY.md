# AnimeVault Dashboard — Animation Inventory

**Reference:** `Dashboard.html` (the attached Phase 1 reference, 3,043 lines)
**Target:** `src/animevault/ui/web/src/Dashboard26.jsx` and `dashboard26.css` — the shared component used by Classic (`variant="classic"`) and Gacha (`variant="gacha"`)
**Date:** 2026-12-08

This inventory records every animation/transition/visual-feedback effect that can be tied to the reference, the timings taken from the reference, and what the shared implementation does now. Timings are taken from the reference where the reference states them. Where the reference only describes an effect without a number (for example, a canvas particle flow or a staggered widget entrance), the row says so and the current value is marked as new rather than presented as a recovered reference timing.

## Summary

- **Restored from reference:** pulse beacon (1.8 s), bar shimmer sweep (2.8 s), KPI/odometer count-up (650 ms), donut/Chart.js animation (900 ms donut), bar growth (700/500/300 ms classes), treemap hover (300 ms / `scale(1.02)`), live status refresh, sync beacon.
- **Newly added to satisfy the brief:** header/KPI/top-title/widget entrance, widget hover, search focus, top-title hover, loading/empty fade, bar shimmer on the current bar components, semi-gauge draw, constellation packets, chart update policy (`update("none")` on filter changes), refresh spinner, search/top-title transitions.
- **Intentional omissions:** the reference's 2.5 s fake live-telemetry loop, delta badges, Sankey particle canvas, oscilloscope waveform, CSV upload/demo, and a full particle background. These are demo/fake-data systems or canvas visualizations that do not map cleanly to the real data behind Classic/Gacha; porting them would invent data or a visual redesign. The current real-data refresh, sync beacon, activity/empty states and the restored decorative motion replace them.

## A. Entrance and reveal

| ID | Animation / target | Trigger | Duration & easing | Delay / stagger | Engine | Reference evidence | Status |
|---|---|---|---|---|---|---|---|
| A1 | Dashboard header (`.d26-header`) — fade/rise | Mount | 420 ms `cubic-bezier(0.22,1,0.36,1)` | None | CSS | Reference has a general dashboard entrance; no distinct header keyframe. | New/restored to brief. |
| A2 | KPI cards (`.d26-kpis .d26-kpi`) — stagger in | Mount | 520 ms `cubic-bezier(0.22,1,0.36,1)` | 45 ms per card, 0–225 ms | CSS | Reference KPI ticker appears with the dashboard; no separate stagger recovered. | New/restored to brief. |
| A3 | KPI heading (`.d26-kpis-head`) — fade/rise | Mount | 480 ms `cubic-bezier(0.22,1,0.36,1)` | None | CSS | General dashboard entrance. | New/restored to brief. |
| A4 | Top-title strip (`.d26-toptitles-head`) — fade/rise; ranking control enters 140 ms later | Mount | 480 ms / 520 ms `cubic-bezier(0.22,1,0.36,1)` | 0 ms / 140 ms | CSS | General dashboard entrance. | New/restored to brief. |
| A5 | Widget cards (`.d26-widget`) — opacity/transform reveal on first visibility | First `IntersectionObserver` intersect (threshold 0.08, root margin 40 px) | 520 ms `cubic-bezier(0.22,1,0.36,1)`, opacity 0→1, translateY(14px)→0 | 40 ms per widget index, capped at 12 steps (0–480 ms), `once` | CSS + JS (`useInView`) | Reference shows staggered widget appearance; exact per-widget delay not recovered. | Restored/implemented (was missing). |
| A6 | Widget hover (`.d26-widget:hover`) — lift, border/elevation | Pointer hover | 180 ms `ease` | None | CSS | Reference card hover/elevation. | New/restored to brief. |
| A7 | Treemap tile hover (`.d26-treemap-tile:hover`) — scale/elevate | Pointer hover | 300 ms `cubic-bezier(0.22,1,0.36,1)`, `scale(1.02)` | None | CSS | Reference: line 1591 verified — `transition-all duration-300 hover:scale-[1.02]`. | Restored (was present/retained). |

## B. KPI, odometer and progress

| ID | Animation / target | Trigger | Duration & easing | Delay / stagger | Engine | Reference evidence | Status |
|---|---|---|---|---|---|---|---|
| B1 | KPI count-up — six KPI values (Total Entries, Episodes, Chapters, Watch Hours, Avg Progress, Favorites) | Mount and data change | 650 ms cubic ease-out (reference `animateNumber` default 650) | None; KPI cards themselves stagger 45 ms | JS (rAF/ease counter) | Reference: `animateNumber` lines 1067–1082, calls at 1190–1195. | Restored (was missing). |
| B2 | Watch-Hours odometer — Watch Hours KPI | Mount and data change | 650 ms, 1 decimal, `h` suffix | None | JS (`animateNumber(...,1,"h")` equivalent) | Reference: `animateNumber(..., 1, "h")` calls (1190–1195). | Restored (was missing). |
| B3 | Avg Progress count-up — Avg Progress KPI | Mount and data change | 650 ms, 1 decimal, `%` suffix | None | JS | Reference: `animateNumber(..., 1, "%")` call (1190–1195). | Restored (was missing). |
| B4 | KPI value flash — `.d26-kpi-value.is-flashing` | Subsequent KPI data change | 700 ms ease-out (current) | None | CSS | Reference has a 2.2 s `floatUpFade` for its live delta badge, not a value flash. | New/simplified (was missing). |
| B5 | Live delta badge — reference `#kpi…Delta` spans and `triggerDeltaBadge` | 2.5 s fake telemetry tick | 2.2 s `floatUpFade` 2.2 s `ease-out` | None | CSS/JS | Reference: `triggerDeltaBadge` 1085, live telemetry 2664–2696. | **Intentional omission** — tied to simulated 2.5 s telemetry; real data-change flash replaces it. |
| B6 | Semi-gauge draw — two `.d26-gauge` arcs | Mount | 600 ms ease (current; reference canvas draw, no explicit SVG timing) | One-frame mount delay | SVG/CSS | Reference uses canvas gauge drawing; no explicit SVG duration. | Restored/implemented (was missing; timing is current). |
| B7 | Bar growth — leader, marathon main, DB coverage, decade, stacked status, tier pyramid | Mount and data change | 700 ms `cubic-bezier(0.22,1,0.36,1)` (reference `duration-700` classes at 1348, 1367, 1522, 1718, 1745, 2501, 2567); tier pyramid 500 ms (existing CSS, line 1394 verified — `transition-all duration-500 group-hover:scale-[1.03]`) | None | CSS | Reference Tailwind durations. | Restored (was missing/partial). |
| B8 | Bar shimmer — main bar fills (`.d26-leader-track i`, marathon main, DB, decade, stacked segments) | Continuous | 2.8 s `linear` infinite; `translateX(-100%)` → `translateX(200%)`; 25% white gradient | None | CSS | Reference: `shimmerSweep` 125–135 and `bar-shimmer` classes on bars. | Restored (was missing). |
| B9 | Stacked/status segment width — Media × Status stacked bar | Data change | 700 ms width transition | None | CSS | Reference: stacked bar `duration-700` (1348/1367). | Restored. |
| B10 | Marathon watched overlay — watched bar width | Data change | 700 ms width transition | None | CSS | Reference: marathon bar classes 1522/1718/1745. | Restored. |
| B11 | Decade momentum bar width | Data change | 700 ms width transition | None | CSS | Reference: decade bar classes 1718/1745. | Restored. |
| B12 | Tier pyramid bar width | Mount and data change | 500 ms width transition (existing CSS) | None | CSS | Reference: line 1394 verified — pyramid bar `transition-all duration-500 group-hover:scale-[1.03]`. | Retained/restored. |

## C. Charts

| ID | Animation / target | Trigger | Duration & easing | Delay / stagger | Engine | Reference evidence | Status |
|---|---|---|---|---|---|---|---|
| C1 | Chart entrance — all 12 canvases | Mount | 450 ms Chart.js app base (reference does not specify per-chart durations except the donut) | None; charts mount in widget order | Chart.js | Reference: line 1311 verified — `animation: { animateRotate: true, animateScale: true, duration: 900 }`; other charts use Chart.js defaults. | Restored base / donut config. |
| C2 | Donut/pie draw — media donut | Mount | 900 ms, `animateRotate` + `animateScale` | None | Chart.js | Reference: line 1311 verified — `animation: { animateRotate: true, animateScale: true, duration: 900 }`. | Restored. |
| C3 | Line/area/bar/histogram/radar/polar draw — corresponding charts | Mount | 450 ms app base (reference default) | None | Chart.js | Reference: no explicit per-chart animation. | Retained base. |
| C4 | Chart data update on filter — all charts | Filter/data change | `update("none")` — no entrance replay; Burndown uses `update("active")` on pace changes | None | Chart.js | Reference re-renders; the brief requires not replaying all chart entrances on filter changes. | Restored policy (verified: 8 `none` updates, 12 canvases, no recreation). |
| C5 | Burndown pace animation — burndown line | Pace/data change | Chart.js active animation (450 ms app base) | None | Chart.js | Reference live data redraw; current keeps Burndown animated on pace. | Restored/kept. |
| C6 | Tooltip transitions — all charts | Hover/focus | 150 ms configured in the shared tooltip options (current); Chart.js default tooltip transition otherwise | None | Chart.js | Reference: no explicit tooltip animation. | New/restored to brief. |
| C7 | Heatmap cell reveal — media/status matrix cells and velocity cells | Mount (each cell enters when the heatmap is revealed) | 420 ms opacity ease | 0–240 ms for velocity (10 ms/week + 4 ms/day), 0–220 ms for the matrix; CSS animation delay | CSS | Reference heatmap render functions (517/761, 1224–1255, 1651+, 2514+) do not contain an explicit cell animation in the inspected markup. | New/restored to brief (no recovered reference timing). |
| C8 | Treemap transitions — `.d26-treemap-tile` | Mount (via widget reveal) and hover | 300 ms hover ease (mount via widget entrance) | None | CSS | Reference: line 1591 verified — `transition-all duration-300 hover:scale-[1.02]`. | Restored/retained. |

## D. Interactive, decorative and feedback

| ID | Animation / target | Trigger | Duration & easing | Delay / stagger | Engine | Reference evidence | Status |
|---|---|---|---|---|---|---|---|
| D1 | Sync beacon — `.d26-sync-dot` | Continuous | 1.8 s infinite `ease-in-out`; scale 1→1.45→1, opacity 1→0.45→1 | None | CSS | Reference: lines 107–113 verified — `50% { transform: scale(1.45); opacity: 0.45; }`; `animation: pulseBeacon 1.8s infinite ease-in-out`. | Restored. |
| D2 | Constellation packet movement — SVG packet circles on visible edges | Continuous | **Estimates/current implementation, not reference:** per edge 4.0–7.2 s (4 + 0.8 × (edge index % 5)), indefinite; negative begin 0–2.4 s for a staggered loop | Per edge | SVG SMIL | Reference: interactive constellation canvas animation (2231–2390; rAF 2388/2390); no explicit packet timing in the canvas code. | Restored/implemented; timing is an estimate/current value (reference has continuous packets). |
| D3 | Constellation edge/node hover | Pointer hover | Existing CSS/JS hover (no new timing) | None | CSS/JS | Reference: interactive constellation. | Retained. |
| D4 | Refresh feedback — refresh button spinner/text and sync line update | Click / data load | 700 ms spinner/text and sync beacon pulse while refreshing | None | CSS + JS | Reference has live sync/toast behavior, not a button spinner. | New/restored to brief. |
| D5 | Loading / error / empty fade — `.d26-loading`, `.d26-error`, `.d26-empty` | Mount | 320 ms `d26PanelIn` | None | CSS | Reference has loading/empty states; no explicit fade recovered. | New/restored to brief. |
| D6 | Search focus — search input border/shadow/background | Focus | 160 ms `ease` | None | CSS | Reference has a search field; no explicit transition recovered. | New/restored to brief. |
| D7 | Top-title hover — top-title buttons | Pointer hover | 160 ms `ease` (background/color) | None | CSS | Reference has a top-title strip; no explicit transition recovered. | New/restored to brief. |
| D8 | Filter pills — media pills hover/active | Hover/active | 160 ms `ease` (color/background/border-color); active background/box-shadow | None | CSS | Reference pills have transitions and active states. | Already present/retained. |
| D9 | Active filter feedback — active pills and dependent data/chart state | Active filter | Existing active styles; data/chart updates follow | None | CSS/JS | Reference active filter state. | Already present/retained. |
| D10 | Origin & Sync Source particle Sankey — reference widget 14 | Continuous | Reference rAF canvas flow (1752–1857); no fixed timing | Continuous | JS/canvas | Reference: custom particle Sankey. | **Intentional omission** — the current source/coverage widget is a different data view; a particle canvas would be a redesign/fake flow. |
| D11 | Live Vault Activity oscilloscope waveform — reference widget 18 | Continuous | Reference rAF waveform (1991–2055); no fixed timing | Continuous | JS/canvas | Reference: oscilloscope + event log. | **Intentional omission** — synthetic waveform would be fake data; the current activity feed/sparkline and sync beacon carry the signal. |
| D12 | Live telemetry / CSV / demo — reference header/KPIs | 2.5 s interval | 2.5 s tick; delta badges 2.2 s; live dot 1.8 s | Interval | JS/CSS | Reference: 2664–2696. | **Intentional omission** — real-data app; fake telemetry would be misleading. Current refresh/spinner and real data updates replace it. |
| D13 | Background particle field / decorative continuous background | Continuous | Reference decorative background; no fixed timing | Continuous | CSS/canvas | Reference decorative background. | **Not ported** — the current dashboard uses a static gradient; adding a particle field would be a redesign and overlaps the deliberate no-particle constraint. The restored decorative motion is the beacon, bar shimmer and constellation packets. |

## Notes

- Both Classic and Gacha share `Dashboard26`; the animation code is not duplicated. The only variant differences are the `d26-app--classic` / `d26-app--gacha` classes and the data/labels passed in.
- Reduced motion: `useReducedMotion()` reads `prefers-reduced-motion` and the app's `motionAllowed` setting; `data-motion="off"` suppresses CSS animations/transitions and the JS ticker starts at the final values. The reduced-motion path was verified with `Emulation.setEmulatedMedia`.
- Chart filter changes use `chart.update("none")` so a filter change does not replay every entrance; the Burndown keeps an active animation when its pace changes. The chart update counter was instrumented: 12 canvases, 12 initial updates, filter changes produce `update("none")` updates without recreation.
- No animation replays on mount for widgets that are off-screen; the `IntersectionObserver` reveal is once-only. KPI count-up runs on mount and on genuine data changes, not on every render/filter change.
- The reference's fake live-telemetry, delta-badge, Sankey and oscilloscope systems are not represented as data in this dashboard. The current UI uses the real dashboard data, a real refresh cycle, and the restored decorative motion only.