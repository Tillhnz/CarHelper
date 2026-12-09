import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

/** Heatmap als eigene Leaflet-Ebene: Punkte als weiche Flecken auf einer Graustufen-Fläche, dann eingefärbt.
 *  Ein Farbton von hell nach dunkel (Signalorange), damit „mehr“ eindeutig „dunkler/kräftiger“ heißt. */
const STOPS = [
  [0.0, [255, 210, 188, 0]],
  [0.25, [255, 176, 138, 150]],
  [0.55, [255, 122, 66, 210]],
  [0.8, [235, 80, 20, 235]],
  [1.0, [170, 45, 8, 250]],
];

function palette() {
  const p = new Uint8ClampedArray(256 * 4);
  for (let i = 0; i < 256; i++) {
    const t = i / 255;
    let k = 0;
    while (k < STOPS.length - 2 && t > STOPS[k + 1][0]) k++;
    const [a, ca] = STOPS[k];
    const [b, cb] = STOPS[k + 1];
    const f = Math.min(1, Math.max(0, (t - a) / (b - a)));
    for (let c = 0; c < 4; c++) p[i * 4 + c] = ca[c] + (cb[c] - ca[c]) * f;
  }
  return p;
}

const HeatLayer = L.Layer.extend({
  initialize(points) { this._points = points; this._pal = palette(); },
  setPoints(points) { this._points = points; if (this._map) this._draw(); },
  onAdd(map) {
    this._canvas = L.DomUtil.create("canvas", "heat-canvas leaflet-zoom-hide");
    map.getPanes().overlayPane.appendChild(this._canvas);
    map.on("moveend zoomend resize", this._draw, this);
    this._draw();
  },
  onRemove(map) {
    this._canvas.remove();
    map.off("moveend zoomend resize", this._draw, this);
  },
  _draw() {
    const map = this._map;
    const size = map.getSize();
    if (!size.x || !size.y) return; // Karte noch nicht sichtbar (z. B. im aufgehenden Blatt)
    const dpr = window.devicePixelRatio || 1;
    const cv = this._canvas;
    L.DomUtil.setPosition(cv, map.containerPointToLayerPoint([0, 0]));
    cv.width = size.x * dpr;
    cv.height = size.y * dpr;
    cv.style.width = `${size.x}px`;
    cv.style.height = `${size.y}px`;
    const ctx = cv.getContext("2d");
    ctx.clearRect(0, 0, cv.width, cv.height);
    // Fleckgröße wächst mit dem Zoom, damit Straßen bei Nähe als Linien lesbar bleiben
    const z = map.getZoom();
    const r = Math.round(Math.max(5, Math.min(16, 3 + z * 0.75)) * dpr);
    const stamp = document.createElement("canvas");
    stamp.width = stamp.height = r * 2;
    const sc = stamp.getContext("2d");
    const g = sc.createRadialGradient(r, r, 0, r, r, r);
    g.addColorStop(0, "rgba(0,0,0,1)");
    g.addColorStop(1, "rgba(0,0,0,0)");
    sc.fillStyle = g;
    sc.fillRect(0, 0, r * 2, r * 2);
    const b = map.getBounds().pad(0.1);
    for (const [lat, lon, w] of this._points) {
      if (!b.contains([lat, lon])) continue;
      const p = map.latLngToContainerPoint([lat, lon]);
      ctx.globalAlpha = Math.min(1, 0.12 + Math.sqrt(w) * 0.55);
      ctx.drawImage(stamp, p.x * dpr - r, p.y * dpr - r);
    }
    const img = ctx.getImageData(0, 0, cv.width, cv.height);
    const d = img.data;
    const pal = this._pal;
    for (let i = 3; i < d.length; i += 4) {
      const a = d[i];
      if (!a) continue;
      const j = a * 4;
      d[i - 3] = pal[j]; d[i - 2] = pal[j + 1]; d[i - 1] = pal[j + 2]; d[i] = pal[j + 3];
    }
    ctx.putImageData(img, 0, 0);
  },
});

function isDark() {
  const t = document.documentElement.dataset.theme;
  if (t === "dark") return true;
  if (t === "light") return false;
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches;
}

/** Karte mit Heatmap. points: [[lat, lon, gewicht 0..1]]; track: optionale Linie einer Fahrt. */
export default function HeatMap({ points = [], bounds, track, height = 340, label = "Karte" }) {
  const el = useRef(null);
  const map = useRef(null);
  const heat = useRef(null);
  const line = useRef(null);

  useEffect(() => {
    // Auf dem Handy schiebt ein Finger die Seite, nicht die Karte; zoomen geht mit zwei Fingern oder den Knöpfen
    const m = L.map(el.current, { zoomControl: true, attributionControl: true, scrollWheelZoom: false, dragging: !L.Browser.mobile });
    const style = isDark() ? "dark_all" : "light_all";
    L.tileLayer(`https://{s}.basemaps.cartocdn.com/${style}/{z}/{x}/{y}{r}.png`, {
      maxZoom: 19, subdomains: "abcd",
      attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>-Mitwirkende © <a href="https://carto.com/attributions">CARTO</a>',
    }).addTo(m);
    m.setView([51.2, 10.4], 5);
    heat.current = new HeatLayer([]).addTo(m);
    map.current = m;
    const ro = new ResizeObserver(() => m.invalidateSize());
    ro.observe(el.current);
    return () => { ro.disconnect(); m.remove(); };
  }, []);

  useEffect(() => {
    heat.current?.setPoints(points);
    if (bounds && map.current) map.current.fitBounds(bounds, { padding: [24, 24], maxZoom: 15 });
  }, [points, bounds]);

  useEffect(() => {
    const m = map.current;
    if (!m) return;
    line.current?.remove();
    if (track?.length > 1) {
      line.current = L.polyline(track, { color: "#FF5B1F", weight: 4, opacity: 0.9 }).addTo(m);
      m.fitBounds(line.current.getBounds(), { padding: [24, 24], maxZoom: 16 });
    }
  }, [track]);

  return <div ref={el} className="map" style={{ height }} role="img" aria-label={label} />;
}
