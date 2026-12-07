import { useLayoutEffect, useRef, useState } from "react";

// Schlanke SVG-Diagramme: eine Achse, dünne Marken, Hover mit Tooltip, Legende ab zwei Reihen.

function niceMax(v) {
  if (v <= 0) return 1;
  const p = 10 ** Math.floor(Math.log10(v));
  const n = v / p;
  return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 2.5 ? 2.5 : n <= 5 ? 5 : 10) * p;
}

function ticks(min, max, count = 4) {
  const step = (max - min) / count;
  return Array.from({ length: count + 1 }, (_, i) => min + step * i);
}

/** Tooltip-Zustand und die echte Breite des Diagramms (damit Schrift und Linien nicht mitskalieren). */
function useTip() {
  const ref = useRef(null);
  const [tip, setTip] = useState(null);
  const [width, setWidth] = useState(640);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setWidth(Math.max(280, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return { ref, tip, setTip, width };
}

/** Linie über der Zeit. points: [{x: label, y: number, sub?: string}] */
export function LineChart({ points, unit, format = (v) => v, height = 220, yMin: forcedMin, label }) {
  const { ref, tip, setTip, width: W } = useTip();
  const H = height, L = 44, R = 12, T = 12, B = 26;
  if (!points.length) return null;
  const ys = points.map((p) => p.y);
  let lo = forcedMin ?? Math.min(...ys), hi = Math.max(...ys);
  if (hi - lo < 1e-9) { lo -= 1; hi += 1; }
  const pad = (hi - lo) * 0.15;
  lo = forcedMin ?? Math.max(0, lo - pad);
  hi = hi + pad;
  const x = (i) => L + (points.length === 1 ? (W - L - R) / 2 : (i * (W - L - R)) / (points.length - 1));
  const y = (v) => T + (H - T - B) * (1 - (v - lo) / (hi - lo));
  const d = points.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p.y).toFixed(1)}`).join("");
  const every = Math.max(1, Math.ceil(points.length / Math.max(3, Math.floor(W / 110))));

  const onMove = (e) => {
    const box = ref.current.getBoundingClientRect();
    const px = ((e.clientX - box.left) / box.width) * W;
    const i = Math.max(0, Math.min(points.length - 1, Math.round(((px - L) / (W - L - R)) * (points.length - 1))));
    setTip({ i, left: (x(i) / W) * box.width, top: (y(points[i].y) / H) * box.height });
  };

  return (
    <div className="chart" ref={ref} onMouseMove={onMove} onMouseLeave={() => setTip(null)} role="img" aria-label={label}>
      <svg viewBox={`0 0 ${W} ${H}`}>
        <g className="grid">{ticks(lo, hi).map((t) => <line key={t} x1={L} x2={W - R} y1={y(t)} y2={y(t)} />)}</g>
        <g className="axis">
          {ticks(lo, hi).map((t) => <text key={t} x={L - 6} y={y(t)} textAnchor="end" dominantBaseline="central">{format(t)}</text>)}
          {points.map((p, i) => (i % every === 0 || i === points.length - 1) &&
            <text key={i} x={x(i)} y={H - 6} textAnchor="middle">{p.x}</text>)}
        </g>
        <path d={d} fill="none" stroke="var(--series-1)" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
        {points.length <= 40 && points.map((p, i) => (
          <circle key={i} cx={x(i)} cy={y(p.y)} r="3.5" fill="var(--series-1)" stroke="var(--surface)" strokeWidth="2" />
        ))}
        {tip && (
          <g>
            <line x1={x(tip.i)} x2={x(tip.i)} y1={T} y2={H - B} stroke="var(--mute)" strokeDasharray="3 3" />
            <circle cx={x(tip.i)} cy={y(points[tip.i].y)} r="5" fill="var(--series-1)" stroke="var(--surface)" strokeWidth="2" />
          </g>
        )}
      </svg>
      {tip && (
        <div className="chart-tip" style={{ left: tip.left, top: tip.top }}>
          <div>{points[tip.i].label ?? points[tip.i].x}</div>
          <strong>{format(points[tip.i].y)} {unit}</strong>
          {points[tip.i].sub && <div style={{ opacity: 0.8 }}>{points[tip.i].sub}</div>}
        </div>
      )}
    </div>
  );
}

/** Gestapelte Säulen. rows: [{x, label, values: {key: number}}], series: [{key, label, color}] */
export function StackedBars({ rows, series, format = (v) => v, height = 240, label }) {
  const { ref, tip, setTip, width: W } = useTip();
  const H = height, L = 56, R = 8, T = 10, B = 26;
  const totals = rows.map((r) => series.reduce((s, k) => s + (r.values[k.key] || 0), 0));
  const hi = niceMax(Math.max(...totals, 1));
  const slot = (W - L - R) / rows.length;
  const bw = Math.min(34, slot * 0.62);
  const y = (v) => T + (H - T - B) * (1 - v / hi);

  return (
    <div className="chart" ref={ref} onMouseLeave={() => setTip(null)} role="img" aria-label={label}>
      <div className="legend">{series.map((s) => <span key={s.key}><i style={{ background: s.color }} />{s.label}</span>)}</div>
      <svg viewBox={`0 0 ${W} ${H}`}>
        <g className="grid">{ticks(0, hi).map((t) => <line key={t} x1={L} x2={W - R} y1={y(t)} y2={y(t)} />)}</g>
        <g className="axis">
          {ticks(0, hi).map((t) => <text key={t} x={L - 6} y={y(t)} textAnchor="end" dominantBaseline="central">{format(t)}</text>)}
          {rows.map((r, i) => (i % Math.max(1, Math.ceil(rows.length / Math.floor((W - L) / 38))) === 0) &&
            <text key={i} x={L + slot * i + slot / 2} y={H - 6} textAnchor="middle">{r.x}</text>)}
        </g>
        {rows.map((r, i) => {
          let acc = 0;
          const cx = L + slot * i + slot / 2;
          const visible = series.filter((s) => (r.values[s.key] || 0) > 0);
          return (
            <g key={i}>
              {visible.map((s, j) => {
                const v = r.values[s.key];
                const y0 = y(acc), y1 = y(acc + v);
                acc += v;
                const top = j === visible.length - 1;
                const h = Math.max(0, y0 - y1 - (top ? 0 : 2)); // 2 px Lücke zwischen Segmenten
                const rad = top ? Math.min(4, h / 2, bw / 2) : 0;
                const x0 = cx - bw / 2, x1 = cx + bw / 2, yt = y0 - h;
                const d = `M${x0},${y0} V${yt + rad} Q${x0},${yt} ${x0 + rad},${yt} H${x1 - rad} Q${x1},${yt} ${x1},${yt + rad} V${y0} Z`;
                return <path key={s.key} fill={s.color} d={d} />;
              })}
              <rect x={L + slot * i} y={T} width={slot} height={H - T - B} fill="transparent"
                onMouseEnter={() => {
                  const box = ref.current.querySelector("svg").getBoundingClientRect();
                  const wrap = ref.current.getBoundingClientRect();
                  setTip({ i, left: (cx / W) * box.width + (box.left - wrap.left), top: (y(totals[i]) / H) * box.height + (box.top - wrap.top) });
                }} />
            </g>
          );
        })}
        <line className="baseline" x1={L} x2={W - R} y1={y(0)} y2={y(0)} />
      </svg>
      {tip && (
        <div className="chart-tip" style={{ left: tip.left, top: tip.top }}>
          <div>{rows[tip.i].label ?? rows[tip.i].x}</div>
          {series.map((s) => (
            <div className="k" key={s.key}><span><i className="sw" style={{ background: s.color }} /> {s.label}</span><span>{format(rows[tip.i].values[s.key] || 0)}</span></div>
          ))}
          <div className="k" style={{ borderTop: "1px solid rgba(255,255,255,.25)", marginTop: 3, paddingTop: 3 }}><strong>Summe</strong><strong>{format(totals[tip.i])}</strong></div>
        </div>
      )}
    </div>
  );
}
