/** Pixel space of the route drawing (841×611, stage toward small y). */

export function toWorld(px, py, venue) {
  const [ox, oy] = venue.map.originPx;
  const s = venue.map.pxPerMeter;
  return { x: (px - ox) / s, z: (py - oy) / s };
}

export function pathGeom(points) {
  const cum = [0];
  let L = 0;
  for (let i = 1; i < points.length; i++) {
    L += Math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1]);
    cum.push(L);
  }
  return { L: L || 1, cum };
}

export function pointOn(points, geom, u) {
  const d = Math.max(0, Math.min(1, u)) * geom.L;
  let i = 1;
  while (i < geom.cum.length && geom.cum[i] < d) i += 1;
  if (i >= points.length) return points[points.length - 1];
  const span = geom.cum[i] - geom.cum[i - 1] || 1;
  const t = (d - geom.cum[i - 1]) / span;
  return [
    points[i - 1][0] + (points[i][0] - points[i - 1][0]) * t,
    points[i - 1][1] + (points[i][1] - points[i - 1][1]) * t,
  ];
}

export function uAt(keys, t) {
  if (!keys?.length) return 0;
  if (t <= keys[0].t) return keys[0].u;
  for (let i = 1; i < keys.length; i++) {
    if (t <= keys[i].t) {
      const a = keys[i - 1];
      const b = keys[i];
      const f = (t - a.t) / (b.t - a.t || 1);
      return a.u + (b.u - a.u) * f;
    }
  }
  return keys[keys.length - 1].u;
}

export function inRect(px, py, rect) {
  const [x0, y0, x1, y1] = rect;
  return px >= x0 && px <= x1 && py >= y0 && py <= y1;
}

export function walkHeight(px, py, venue) {
  if (inRect(px, py, venue.stage.mainRectPx)) return venue.stage.mainHeightM;
  if (inRect(px, py, venue.stage.thrustRectPx)) return venue.stage.thrustHeightM;
  if (inRect(px, py, venue.stage.stepRectPx)) return venue.stage.stepHeightM;
  return 0;
}

export function closestOnRoute(seat, performer, scene, venue) {
  const geom = performer._geom;
  let best = null;
  const steps = 90;
  for (let i = 0; i <= steps; i++) {
    const t = (scene.durationSec * i) / steps;
    const u = uAt(performer.keys, t);
    const p = pointOn(performer.points, geom, u);
    const dPx = Math.hypot(p[0] - seat.px, p[1] - seat.py);
    if (!best || dPx < best.dPx) best = { dPx, t, u, p };
  }
  best.meters = best.dPx / venue.map.pxPerMeter;
  return best;
}

export function fmtTime(sec) {
  const s = Math.max(0, Math.round(sec));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}
