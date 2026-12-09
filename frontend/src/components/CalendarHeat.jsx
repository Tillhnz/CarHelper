import { useEffect, useMemo, useRef, useState } from "react";
import { fmtKm } from "../format.js";

// Feste Stufen in km, damit ein Kästchen immer dasselbe bedeutet (nicht relativ zum besten Tag)
const BINS = [[0, "kein Eintrag"], [0.1, "bis 20 km"], [20, "20–60 km"], [60, "60–150 km"], [150, "über 150 km"]];
const level = (km) => (!km ? 0 : km < 20 ? 1 : km < 60 ? 2 : km < 150 ? 3 : 4);
const WD = ["Mo", "", "Mi", "", "Fr", "", ""];
const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const label = (d) => d.toLocaleDateString("de-DE", { weekday: "short", day: "numeric", month: "short", year: "numeric" });

/** Kalender-Heatmap: gefahrene km je Tag, eine Spalte je Woche (Montag oben). */
export default function CalendarHeat({ data }) {
  const wrap = useRef(null);
  const [width, setWidth] = useState(800);
  const [tip, setTip] = useState(null);
  useEffect(() => {
    const ro = new ResizeObserver(([e]) => setWidth(e.contentRect.width));
    ro.observe(wrap.current);
    return () => ro.disconnect();
  }, []);

  const weeks = width < 560 ? 26 : 53;
  const { cols, months, stats } = useMemo(() => {
    const end = new Date(data.end + "T12:00:00");
    const startMon = new Date(end);
    startMon.setDate(end.getDate() - ((end.getDay() + 6) % 7) - (weeks - 1) * 7);
    const cols = [];
    const months = [];
    let total = 0, driven = 0, best = null;
    for (let w = 0; w < weeks; w++) {
      const col = [];
      for (let d = 0; d < 7; d++) {
        const day = new Date(startMon);
        day.setDate(startMon.getDate() + w * 7 + d);
        if (day > end) { col.push(null); continue; }
        const key = iso(day);
        const km = data.days[key] || 0;
        total += km;
        if (km > 0) driven += 1;
        if (km > 0 && (!best || km > best.km)) best = { km, day };
        col.push({ day, key, km });
        if (day.getDate() === 1) months.push([w, day.toLocaleDateString("de-DE", { month: "short" })]);
      }
      cols.push(col);
    }
    return { cols, months, stats: { total, driven, best } };
  }, [data, weeks]);

  const gap = 3;
  const left = 22;
  const cell = Math.max(8, Math.min(16, Math.floor((width - left) / weeks) - gap));
  const w = left + weeks * (cell + gap);
  const h = 16 + 7 * (cell + gap);

  return (
    <div ref={wrap} className="cal-heat">
      <div className="cal-stats">
        <span><strong className="num">{fmtKm(stats.total)} km</strong> in {weeks === 53 ? "12 Monaten" : "6 Monaten"}</span>
        <span><strong className="num">{stats.driven}</strong> Tage gefahren</span>
        {stats.best && <span>Weitester Tag <strong className="num">{fmtKm(stats.best.km)} km</strong> am {stats.best.day.toLocaleDateString("de-DE")}</span>}
      </div>
      <div style={{ position: "relative" }}>
        <svg width={w} height={h} role="img" aria-label={`Gefahrene Kilometer je Tag, ${fmtKm(stats.total)} km insgesamt`}
          onMouseLeave={() => setTip(null)}>
          {months.map(([col, name]) => <text key={`${col}${name}`} x={left + col * (cell + gap)} y={10} className="cal-label">{name}</text>)}
          {WD.map((t, i) => t && <text key={t} x={0} y={16 + i * (cell + gap) + cell - 2} className="cal-label">{t}</text>)}
          {cols.map((col, ci) => col.map((c, di) => c && (
            <rect key={c.key} x={left + ci * (cell + gap)} y={16 + di * (cell + gap)} width={cell} height={cell} rx={Math.min(4, cell / 3)}
              className={`cal-cell l${level(c.km)}`}
              onMouseEnter={() => setTip({ x: left + ci * (cell + gap) + cell / 2, y: 16 + di * (cell + gap), c })}>
              <title>{`${label(c.day)}: ${c.km ? `${fmtKm(c.km)} km` : "keine Fahrt"}`}</title>
            </rect>
          )))}
        </svg>
        {tip && (
          <div className="chart-tip" style={{ left: Math.min(tip.x, w - 150), top: tip.y - 8 }}>
            <strong>{tip.c.km ? `${fmtKm(tip.c.km)} km` : "keine Fahrt"}</strong><br />{label(tip.c.day)}
          </div>
        )}
      </div>
      <div className="cal-legend">
        <span className="muted small">weniger</span>
        {BINS.map(([, t], i) => <span key={t} className={`cal-swatch l${i}`} title={t} aria-label={t} />)}
        <span className="muted small">mehr</span>
        <span className="muted small" style={{ marginLeft: "auto" }}>
          {data.estimated ? "Geschätzt aus deinen Kilometerständen, gleichmäßig auf die Tage verteilt." : "Aus aufgezeichneten Fahrten."}
        </span>
      </div>
    </div>
  );
}
