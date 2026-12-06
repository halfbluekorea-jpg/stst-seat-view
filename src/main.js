import { SeatMap } from "./map2d.js";
import { StageView } from "./view3d.js";
import { analyzeSeat } from "./rating.js";
import { t } from "./i18n.js";
import { closestOnRoute, fmtTime, pathGeom, pointOn, toWorld, uAt, walkHeight } from "./geom.js";

const $ = (id) => document.getElementById(id);

const state = {
  lang: localStorage.getItem("stst-lang") || "ko",
  seats: [],
  venue: null,
  scenes: null,
  tips: [],
  seat: null,
  compare: null,
  sceneId: "starshine",
  group: "all",
  clock: 0,
  playing: false,
  offset: 0,
  audioOn: false,
};

const audio = new Audio();
let audioUrl = null;

function nameOf(obj) {
  if (!obj) return "";
  if (obj.name) return obj.name[state.lang] || obj.name.ko;
  if (obj.ko) return obj[state.lang] || obj.ko;
  return "";
}

function typeLabel(seat) {
  const key = seat.type === "PS" ? "typePS" : seat.type === "P" ? "typeP" : "typeS";
  return t(state.lang, key);
}

function gradeLabel(grade) {
  return t(state.lang, grade);
}

function applyStaticText() {
  document.documentElement.lang = state.lang === "ja" ? "ja" : "ko";
  $("title").textContent = t(state.lang, "title");
  $("subtitle").textContent = t(state.lang, "subtitle");
  $("disclaimer").textContent = t(state.lang, "disclaimer");
  $("lang").textContent = t(state.lang, "otherLang");
  document.querySelectorAll("[data-i]").forEach((el) => {
    el.textContent = t(state.lang, el.dataset.i);
  });
  $("reset-look").textContent = t(state.lang, "resetLook");
  $("compare").textContent = state.compare ? t(state.lang, "compareOff") : t(state.lang, "compare");
  $("approx").textContent = t(state.lang, "approx");
  $("balcony-note").textContent = t(state.lang, "balcony");
  $("edit-note").textContent = t(state.lang, "edit");
  $("tips-sum").textContent = t(state.lang, "tips");
  document.title = t(state.lang, "title");
}

function scene() {
  return state.scenes.scenes.find((s) => s.id === state.sceneId) || state.scenes.scenes[0];
}

function visiblePerformers(sc = scene()) {
  return sc.performers.filter((p) => state.group === "all" || p.group === state.group);
}

function fillSelect(sel, values, current, labeler) {
  sel.innerHTML = "";
  for (const v of values) {
    const opt = document.createElement("option");
    opt.value = String(v);
    opt.textContent = labeler ? labeler(v) : String(v);
    if (String(v) === String(current)) opt.selected = true;
    sel.appendChild(opt);
  }
}

function rowsOf(block) {
  return [...new Set(state.seats.filter((s) => s.block === block).map((s) => s.row))].sort((a, b) => a - b);
}
function numsOf(block, row) {
  return state.seats
    .filter((s) => s.block === block && s.row === Number(row))
    .map((s) => s.number)
    .sort((a, b) => a - b);
}

function syncPicker() {
  const blocks = [...new Set(state.seats.map((s) => s.block))];
  const block = state.seat?.block || blocks[0];
  const rows = rowsOf(block);
  const row = rows.includes(state.seat?.row) ? state.seat.row : rows[0];
  const nums = numsOf(block, row);
  const num = nums.includes(state.seat?.number) ? state.seat.number : nums[0];
  fillSelect($("sel-block"), blocks, block);
  fillSelect($("sel-row"), rows, row, (r) => `${r}`);
  fillSelect($("sel-num"), nums, num);
}

function pickByParts() {
  const block = $("sel-block").value;
  const row = Number($("sel-row").value);
  const num = Number($("sel-num").value);
  const found = state.seats.find((s) => s.block === block && s.row === row && s.number === num);
  if (found) selectSeat(found);
}

function selectSeat(seat, { compare = false } = {}) {
  if (compare) state.compare = seat;
  else state.seat = seat;
  syncPicker();
  renderCard();
  renderTips();
  map.setSelection(state.seat, state.compare);
  viewA.setSeat(state.seat);
  if (viewB) viewB.setSeat(state.compare || state.seat);
  $("label-a").textContent = `${t(state.lang, "leftSeat")} · ${state.seat.id}`;
  if (state.compare) $("label-b").textContent = `${t(state.lang, "rightSeat")} · ${state.compare.id}`;
}

function renderCard() {
  const seat = state.seat;
  if (!seat) return;
  const info = analyzeSeat(seat, state.seats, state.venue);
  const side = seat.side ? ` · ${t(state.lang, "side")}` : "";
  $("card").innerHTML = `
    <h2>${seat.block} ${seat.row}${t(state.lang, "rowWord")} ${seat.number}</h2>
    <div class="meta">
      <span class="pill ${seat.type.toLowerCase()}">${typeLabel(seat)}${side}</span>
      <span class="pill">${t(state.lang, "grade")} <b class="grade-${info.grade}">${gradeLabel(info.grade)}</b></span>
      <span class="pill">${t(state.lang, "score")} ${info.score}</span>
    </div>
    <p class="hint">${t(state.lang, "flatNote")}</p>
    <div class="stats">
      <div class="stat"><b>${info.distThrust.toFixed(1)} ${t(state.lang, "meter")}</b><span>${t(state.lang, "distThrust")}</span></div>
      <div class="stat"><b>${info.distStage.toFixed(1)} ${t(state.lang, "meter")}</b><span>${t(state.lang, "distStage")}</span></div>
      <div class="stat"><b>${info.blocked} ${t(state.lang, "people")}</b><span>${t(state.lang, "blocked")}</span></div>
      <div class="stat"><b>${info.eyeY.toFixed(2)} ${t(state.lang, "meter")}</b><span>${t(state.lang, "eye")}</span></div>
    </div>`;
}

function tipMatches(tip, seat) {
  if (!seat) return false;
  if (tip.seats?.includes(seat.id)) return true;
  if (tip.blocks?.includes(seat.block)) return true;
  if (tip.rows?.includes(seat.row) && (!tip.blocks?.length || tip.blocks.includes(seat.block))) return true;
  return false;
}

function renderTips() {
  const related = state.tips.filter((tip) => tipMatches(tip, state.seat));
  const list = related.length ? related : state.tips;
  $("tips-sum").textContent = related.length ? t(state.lang, "tips") : t(state.lang, "allTips");
  $("tips-body").innerHTML = list
    .map(
      (tip) => `<article class="tip">
        <div class="when">${tip.date} · ${t(state.lang, "likes")} ${tip.likes}</div>
        <div>${escapeHtml(tip.text)}</div>
        <div><a href="${tip.url}" target="_blank" rel="noreferrer">${t(state.lang, "original")}</a></div>
      </article>`,
    )
    .join("");
}

function escapeHtml(s) {
  return s.replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
}

function lightingAt(sc, time) {
  const keys = sc.lighting || [];
  if (!keys.length) return { key: "#fff0d0", floor: "#24368a" };
  let a = keys[0];
  let b = keys[keys.length - 1];
  for (let i = 1; i < keys.length; i++) {
    if (time <= keys[i].t) {
      a = keys[i - 1];
      b = keys[i];
      break;
    }
  }
  return time < b.t ? a : b;
}

function actorPose(p, sc, time) {
  const u = uAt(p.keys, time);
  const [px, py] = pointOn(p.points, p._geom, u);
  const w = toWorld(px, py, state.venue);
  const stand = walkHeight(px, py, state.venue) + 1.45;
  return { id: p.id, name: nameOf(p), color: p.color, px, py, x: w.x, y: stand, z: w.z, group: p.group };
}

function updateMotion(drawMap) {
  const sc = scene();
  const time = state.clock;
  const performers = visiblePerformers(sc);
  const actors = performers.map((p) => actorPose(p, sc, time));
  const light = lightingAt(sc, time);
  viewA.setLighting(light.key, light.floor);
  viewA.setActors(actors);
  if (viewB) {
    viewB.setLighting(light.key, light.floor);
    viewB.setActors(actors);
  }
  if (drawMap) map.setRoutes(performers, actors);
  else {
    map.routes = performers;
    map.actors = actors;
    map.lang = state.lang;
    map.draw();
  }
  const scrub = $("scrub");
  if (scrub && document.activeElement !== scrub) scrub.value = String(time);
  const clockEl = $("clock");
  if (clockEl) clockEl.textContent = `${fmtTime(time)} / ${fmtTime(sc.durationSec)}`;
  const list = $("actors");
  if (!list || !state.seat) return;
  const bits = performers.map((p) => {
    const near = closestOnRoute(state.seat, p, sc, state.venue);
    const now = actorPose(p, sc, time);
    const nowM = Math.hypot(now.px - state.seat.px, now.py - state.seat.py) / state.venue.map.pxPerMeter;
    const hot = Math.abs(time - near.t) < 2.2;
    return `<div class="actor">
      <i class="dot" style="background:${p.color}"></i>
      <span>${nameOf(p)}${hot ? " · " + t(state.lang, "closest") : ""}<br><small>${t(state.lang, "closest")} ${fmtTime(near.t)} · ${near.meters.toFixed(1)}m</small></span>
      <span>${t(state.lang, "now")} ${nowM.toFixed(1)}m</span>
    </div>`;
  });
  list.innerHTML = bits.join("");
}

function renderPlayer() {
  const sc = scene();
  const root = $("player");
  root.innerHTML = `
    <h2>${t(state.lang, "scene")}</h2>
    <div class="scene-row">
      <select id="scene"></select>
      <span class="status" id="status"></span>
    </div>
    <div class="filters" id="filters"></div>
    <p class="hint" id="expect"></p>
    <div class="transport">
      <button id="play" type="button"></button>
      <span id="clock"></span>
    </div>
    <input id="scrub" class="scrub" type="range" min="0" max="${sc.durationSec}" step="0.1" value="${state.clock}" />
    <label class="drop" id="drop">
      <input id="file" type="file" accept="audio/*" />
      <span id="drop-label"></span>
    </label>
    <p class="hint" id="audio-help"></p>
    <label class="hint">${t(state.lang, "offset")} <input id="offset" type="range" min="-20" max="20" step="0.1" value="${state.offset}" /> <span id="offset-val"></span></label>
    <p class="hint" id="audio-warn" hidden></p>
    <div class="actors" id="actors"></div>`;

  const sel = $("scene");
  for (const item of state.scenes.scenes) {
    const opt = document.createElement("option");
    opt.value = item.id;
    opt.textContent = nameOf(item.title) ? item.title[state.lang] || item.title.ko : item.id;
    opt.selected = item.id === sc.id;
    sel.appendChild(opt);
  }
  $("status").textContent = sc.statusLabel[state.lang] || sc.statusLabel.ko;
  $("expect").textContent = `${t(state.lang, "expect")}: ${sc.audioExpect}`;
  $("play").textContent = state.playing ? t(state.lang, "pause") : t(state.lang, "play");
  $("drop-label").textContent = state.audioOn ? audio.nameLabel || t(state.lang, "audio") : t(state.lang, "audioDrop");
  $("audio-help").textContent = t(state.lang, "audioHelp");
  $("offset-val").textContent = `${Number(state.offset).toFixed(1)}s`;

  const groups = [...new Set(sc.performers.map((p) => p.group))];
  const filters = $("filters");
  for (const g of ["all", ...groups]) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = t(state.lang, g === "all" ? "all" : g);
    btn.className = state.group === g ? "active" : "";
    btn.addEventListener("click", () => {
      state.group = g;
      renderPlayer();
      pushRoutes();
    });
    filters.appendChild(btn);
  }

  sel.addEventListener("change", () => {
    state.sceneId = sel.value;
    state.group = "all";
    state.clock = 0;
    state.playing = false;
    audio.pause();
    renderPlayer();
    pushRoutes();
  });
  $("play").addEventListener("click", togglePlay);
  $("scrub").addEventListener("input", () => {
    state.clock = Number($("scrub").value);
    if (state.audioOn && audio.src) {
      const next = Math.max(0, state.clock - state.offset);
      if (Number.isFinite(audio.duration)) audio.currentTime = Math.min(next, Math.max(0, audio.duration - 0.05));
    }
    updateMotion(false);
  });
  $("offset").addEventListener("input", () => {
    state.offset = Number($("offset").value);
    $("offset-val").textContent = `${state.offset.toFixed(1)}s`;
  });
  const file = $("file");
  const drop = $("drop");
  file.addEventListener("change", () => takeFile(file.files[0]));
  drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("hot"); });
  drop.addEventListener("dragleave", () => drop.classList.remove("hot"));
  drop.addEventListener("drop", (e) => {
    e.preventDefault();
    drop.classList.remove("hot");
    takeFile(e.dataTransfer.files[0]);
  });
  pushRoutes();
}

function takeFile(file) {
  if (!file) return;
  if (audioUrl) URL.revokeObjectURL(audioUrl);
  audioUrl = URL.createObjectURL(file);
  audio.src = audioUrl;
  audio.nameLabel = file.name;
  state.audioOn = true;
  $("drop-label").textContent = file.name;
  audio.onloadedmetadata = () => {
    const warn = $("audio-warn");
    const expect = scene().durationSec;
    if (Math.abs(audio.duration - expect) > 3) {
      warn.hidden = false;
      warn.textContent = t(state.lang, "durationWarn");
    } else warn.hidden = true;
  };
}

async function togglePlay() {
  if (state.playing) {
    state.playing = false;
    audio.pause();
    $("play").textContent = t(state.lang, "play");
    return;
  }
  state.playing = true;
  $("play").textContent = t(state.lang, "pause");
  if (state.audioOn && audio.src) {
    const next = Math.max(0, state.clock - state.offset);
    try {
      audio.currentTime = next;
      await audio.play();
    } catch {
      state.playing = false;
      $("play").textContent = t(state.lang, "play");
    }
  }
}

function pushRoutes() {
  const sc = scene();
  const performers = visiblePerformers(sc);
  for (const p of sc.performers) {
    if (!p._geom) p._geom = pathGeom(p.points);
  }
  viewA.setRoutes(performers);
  if (viewB) viewB.setRoutes(performers);
  map.highlights = sc.highlights || [];
  updateMotion(true);
}

let map;
let viewA;
let viewB;

function ensureCompare() {
  const box = $("box-b");
  const stages = $("stages");
  if (state.compare) {
    box.hidden = false;
    stages.classList.add("compare");
    if (!viewB) {
      viewB = new StageView($("view-b"), state.venue, state.seats);
      viewB.setHeads($("heads").checked);
    }
    viewB.setSeat(state.compare);
    pushRoutes();
  } else {
    box.hidden = true;
    stages.classList.remove("compare");
  }
  $("compare").textContent = state.compare ? t(state.lang, "compareOff") : t(state.lang, "compare");
}

function loop(now) {
  if (!loop.last) loop.last = now;
  const dt = Math.min(0.05, (now - loop.last) / 1000);
  loop.last = now;
  if (state.playing) {
    if (state.audioOn && audio.src && !audio.paused) state.clock = Math.max(0, audio.currentTime + state.offset);
    else state.clock += dt;
    if (state.clock >= scene().durationSec) {
      state.clock = scene().durationSec;
      state.playing = false;
      audio.pause();
      const btn = $("play");
      if (btn) btn.textContent = t(state.lang, "play");
    }
    updateMotion(false);
  }
  viewA.render();
  if (viewB && state.compare) viewB.render();
  requestAnimationFrame(loop);
}

async function boot() {
  const base = import.meta.env.BASE_URL;
  const load = (name) => fetch(`${base}data/${name}`).then((r) => {
    if (!r.ok) throw new Error(`${name} ${r.status}`);
    return r.json();
  });
  const [venue, seatDoc, sceneDoc, tipDoc] = await Promise.all([
    load("venue.json"),
    load("seats.json"),
    load("scenes.json"),
    load("tips.json"),
  ]);
  state.venue = venue;
  state.seats = seatDoc.seats;
  state.scenes = sceneDoc;
  state.tips = tipDoc.tips;
  for (const sc of state.scenes.scenes) {
    for (const p of sc.performers) p._geom = pathGeom(p.points);
  }
  applyStaticText();
  map = new SeatMap($("map"), venue, state.seats, (seat) => selectSeat(seat));
  viewA = new StageView($("view-a"), venue, state.seats);
  const prefer = state.seats.find((s) => s.block === "B" && s.row === 1 && s.number === 1) || state.seats[0];
  selectSeat(prefer);
  renderPlayer();

  $("lang").addEventListener("click", () => {
    state.lang = state.lang === "ko" ? "ja" : "ko";
    localStorage.setItem("stst-lang", state.lang);
    applyStaticText();
    renderCard();
    renderTips();
    renderPlayer();
    map.lang = state.lang;
    map.draw();
  });
  $("sel-block").addEventListener("change", () => {
    const block = $("sel-block").value;
    const row = rowsOf(block)[0];
    const num = numsOf(block, row)[0];
    fillSelect($("sel-row"), rowsOf(block), row);
    fillSelect($("sel-num"), numsOf(block, row), num);
    pickByParts();
  });
  $("sel-row").addEventListener("change", () => {
    const block = $("sel-block").value;
    const row = Number($("sel-row").value);
    const nums = numsOf(block, row);
    fillSelect($("sel-num"), nums, nums[0]);
    pickByParts();
  });
  $("sel-num").addEventListener("change", pickByParts);
  $("heads").addEventListener("change", () => {
    viewA.setHeads($("heads").checked);
    if (viewB) viewB.setHeads($("heads").checked);
  });
  $("reset-look").addEventListener("click", () => {
    viewA.resetLook();
    if (viewB) viewB.resetLook();
  });
  $("compare").addEventListener("click", () => {
    if (state.compare) state.compare = null;
    else {
      const back = state.seats.find((s) => s.block === "C" && s.row >= 5) || state.seats[state.seats.length - 1];
      state.compare = state.seat.id === back.id ? state.seats.find((s) => s.type === "PS") || back : back;
    }
    ensureCompare();
    map.setSelection(state.seat, state.compare);
  });
  window.addEventListener("keydown", (e) => {
    if (e.code === "Space" && e.target.tagName !== "INPUT" && e.target.tagName !== "SELECT" && e.target.tagName !== "TEXTAREA") {
      e.preventDefault();
      togglePlay();
    }
  });
  requestAnimationFrame(loop);
}

boot();
