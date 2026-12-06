import { toWorld } from "./geom.js";

function eyeOf(seat, venue) {
  const p = toWorld(seat.px, seat.py, venue);
  const floor = seat.type === "PS" ? venue.seating.psPlatformM : 0;
  return { x: p.x, y: floor + venue.seating.eyeHeightM, z: p.z, floor };
}

function headOf(seat, venue) {
  const p = toWorld(seat.px, seat.py, venue);
  const floor = seat.type === "PS" ? venue.seating.psPlatformM : 0;
  return {
    x: p.x,
    y: floor + venue.seating.headCenterM,
    z: p.z,
    r: venue.seating.headRadiusM,
  };
}

function rayHit(eye, target, head) {
  const dx = target.x - eye.x;
  const dy = target.y - eye.y;
  const dz = target.z - eye.z;
  const len2 = dx * dx + dy * dy + dz * dz;
  if (len2 < 1e-6) return false;
  const t =
    ((head.x - eye.x) * dx + (head.y - eye.y) * dy + (head.z - eye.z) * dz) / len2;
  if (t <= 0.05 || t >= 0.96) return false;
  const cx = eye.x + dx * t - head.x;
  const cy = eye.y + dy * t - head.y;
  const cz = eye.z + dz * t - head.z;
  return cx * cx + cy * cy + cz * cz < (head.r + 0.12) ** 2;
}

export function analyzeSeat(seat, seats, venue) {
  const eye = eyeOf(seat, venue);
  const tipPx = venue.stage.thrustTipPx;
  const frontPx = venue.stage.stageFrontPx;
  const tip = toWorld(tipPx[0], tipPx[1], venue);
  const front = toWorld(frontPx[0], frontPx[1], venue);
  const thrust = { x: tip.x, y: venue.stage.thrustHeightM + 1.45, z: tip.z };
  const stage = { x: front.x, y: venue.stage.mainHeightM + 1.55, z: front.z };
  const distThrust = Math.hypot(eye.x - tip.x, eye.z - tip.z);
  const distStage = Math.hypot(eye.x - front.x, eye.z - front.z);

  const vx = tip.x - eye.x;
  const vz = tip.z - eye.z;
  const facing = Math.atan2(front.x - eye.x, front.z - eye.z);
  const toTip = Math.atan2(vx, vz);
  let ang = Math.abs(toTip - facing);
  while (ang > Math.PI) ang -= Math.PI * 2;
  ang = Math.abs(ang);

  let blocked = 0;
  const blockers = [];
  for (const other of seats) {
    if (other.id === seat.id) continue;
    const hp = headOf(other, venue);
    if (hp.z >= eye.z - 0.28) continue;
    if (Math.abs(hp.x - eye.x) > 1.7) continue;
    if (rayHit(eye, thrust, hp) || rayHit(eye, stage, hp)) {
      blocked += 1;
      blockers.push(other.id);
    }
  }

  let score = 92;
  score -= blocked * 7;
  score -= Math.max(0, distThrust - 3.5) * 2.4;
  score -= (ang * 180) / Math.PI * 0.35;
  if (seat.type === "PS") score += 8;
  if (seat.row <= 2 && seat.type !== "PS") score += 8;
  if (seat.side) score -= 6;
  score = Math.max(8, Math.min(98, Math.round(score)));

  let grade = "poor";
  if (score >= 78) grade = "great";
  else if (score >= 60) grade = "good";
  else if (score >= 42) grade = "ok";

  return {
    score,
    grade,
    blocked,
    blockers,
    distThrust,
    distStage,
    angleDeg: (ang * 180) / Math.PI,
    eyeY: eye.y,
  };
}
