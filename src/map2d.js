const TYPE_FILL = { P: "#f7c3d6", S: "#f8e7a8", PS: "#d5c6f6" };

export class SeatMap {
  constructor(canvas, venue, seats, onPick) {
    this.canvas = canvas;
    this.venue = venue;
    this.seats = seats;
    this.onPick = onPick;
    this.selected = null;
    this.compare = null;
    this.routes = [];
    this.actors = [];
    this.highlights = [];
    this.lang = "ko";
    this._fit = { s: 1, ox: 0, oy: 0 };
    canvas.addEventListener("pointerdown", (e) => this._click(e));
    this.ro = new ResizeObserver(() => this.draw());
    this.ro.observe(canvas.parentElement);
  }

  setSelection(seat, compare) {
    this.selected = seat;
    this.compare = compare;
    this.draw();
  }

  setRoutes(routes, actors) {
    this.routes = routes;
    this.actors = actors;
    this.draw();
  }

  _fitCanvas() {
    const wrap = this.canvas.parentElement;
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    const w = wrap.clientWidth;
    const h = wrap.clientHeight;
    this.canvas.width = Math.max(1, Math.floor(w * dpr));
    this.canvas.height = Math.max(1, Math.floor(h * dpr));
    const s = Math.min(w / 841, h / 611);
    this._fit = { s: s * dpr, ox: ((w - 841 * s) / 2) * dpr, oy: ((h - 611 * s) / 2) * dpr, dpr };
  }

  _xy(px, py) {
    const f = this._fit;
    return [f.ox + px * f.s, f.oy + py * f.s];
  }

  _click(e) {
    const rect = this.canvas.getBoundingClientRect();
    const dpr = this._fit.dpr || 1;
    const x = (e.clientX - rect.left) * dpr;
    const y = (e.clientY - rect.top) * dpr;
    const f = this._fit;
    const px = (x - f.ox) / f.s;
    const py = (y - f.oy) / f.s;
    let best = null;
    let bestD = 16;
    for (const seat of this.seats) {
      const d = Math.hypot(seat.px - px, seat.py - py);
      if (d < bestD) {
        best = seat;
        bestD = d;
      }
    }
    if (best) this.onPick(best);
  }

  draw() {
    this._fitCanvas();
    const ctx = this.canvas.getContext("2d");
    const { s } = this._fit;
    ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
    ctx.save();
    ctx.translate(this._fit.ox, this._fit.oy);
    ctx.scale(s, s);

    ctx.fillStyle = "#fffdfb";
    ctx.fillRect(0, 0, 841, 611);
    ctx.beginPath();
    ctx.arc(422, 298, 307, 0, Math.PI * 2);
    ctx.strokeStyle = "#d7c4e4";
    ctx.lineWidth = 3;
    ctx.stroke();

    const stage = (rect, fill) => {
      const [x0, y0, x1, y1] = rect;
      ctx.fillStyle = fill;
      ctx.beginPath();
      ctx.roundRect(x0, y0, x1 - x0, y1 - y0, 16);
      ctx.fill();
    };
    stage(this.venue.stage.mainRectPx, "#efe6cf");
    stage(this.venue.stage.thrustRectPx, "#e7d7b0");
    stage(this.venue.stage.stepRectPx, "#f3e6c4");
    ctx.fillStyle = "#8d7c62";
    ctx.font = "700 22px Jua, sans-serif";
    ctx.textAlign = "center";
    ctx.fillText(this.lang === "ja" ? "ステージ" : "무대", 420, 150);

    for (const door of this.venue.doors) {
      const [x, y] = this._local(door.px);
      ctx.fillStyle = "#fff";
      ctx.strokeStyle = "#e7b3cc";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(x, y, 11, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = "#9a4d78";
      ctx.font = "700 12px sans-serif";
      ctx.fillText(String(door.id), x, y + 4);
    }

    for (const route of this.routes) {
      if (route.points.length < 2) continue;
      ctx.beginPath();
      route.points.forEach((p, i) => (i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])));
      ctx.strokeStyle = route.color;
      ctx.globalAlpha = 0.85;
      ctx.lineWidth = 3;
      ctx.lineJoin = "round";
      ctx.stroke();
      ctx.globalAlpha = 1;
    }

    const marked = new Map();
    for (const group of this.highlights || []) {
      for (const id of group.seats || []) marked.set(id, group.color || "#55c7e0");
    }
    for (const seat of this.seats) {
      this._seat(ctx, seat, false);
      const color = marked.get(seat.id);
      if (!color) continue;
      ctx.beginPath();
      ctx.arc(seat.px, seat.py, 9, 0, Math.PI * 2);
      ctx.strokeStyle = color;
      ctx.lineWidth = 2;
      ctx.stroke();
    }
    if (this.compare) this._seat(ctx, this.compare, "compare");
    if (this.selected) this._seat(ctx, this.selected, "selected");

    ctx.font = "700 28px Jua, sans-serif";
    ctx.fillStyle = "#6d5678";
    ctx.textAlign = "center";
    const labels = { A: [230, 340], B: [360, 470], C: [490, 470], D: [620, 340] };
    for (const [k, xy] of Object.entries(labels)) ctx.fillText(k, xy[0], xy[1]);

    for (const actor of this.actors) {
      ctx.beginPath();
      ctx.arc(actor.px, actor.py, 8, 0, Math.PI * 2);
      ctx.fillStyle = "#fff";
      ctx.fill();
      ctx.beginPath();
      ctx.arc(actor.px, actor.py, 6, 0, Math.PI * 2);
      ctx.fillStyle = actor.color;
      ctx.fill();
    }
    ctx.restore();
  }

  _local(px) {
    return px;
  }

  _seat(ctx, seat, mode) {
    const ang = Math.atan2(420 - seat.px, 200 - seat.py);
    ctx.save();
    ctx.translate(seat.px, seat.py);
    ctx.rotate(ang);
    ctx.fillStyle = TYPE_FILL[seat.type] || "#eee";
    ctx.strokeStyle = mode === "selected" ? "#3a2a44" : mode === "compare" ? "#3d7ea6" : "rgba(90,60,80,0.35)";
    ctx.lineWidth = mode ? 2.4 : 1;
    ctx.beginPath();
    ctx.roundRect(-7, -5, 14, 10, 2);
    ctx.fill();
    ctx.stroke();
    ctx.restore();
  }
}
