import * as THREE from "three";
import { toWorld } from "./geom.js";

const TYPE_COLOR = { P: 0xf4c0d4, S: 0xf6e3a4, PS: 0xd4c4f4 };

export class StageView {
  constructor(canvas, venue, seats) {
    this.canvas = canvas;
    this.venue = venue;
    this.seats = seats;
    this.yaw = 0;
    this.pitch = -0.08;
    this.showHeads = true;
    this.seat = null;
    this._actors = new Map();
    this._drag = null;

    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
    this.renderer.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x241c38);
    this.scene.fog = new THREE.Fog(0x241c38, 18, 32);
    this.camera = new THREE.PerspectiveCamera(62, 1, 0.08, 60);

    this.scene.add(new THREE.AmbientLight(0xfff4ea, 0.55));
    this.hemi = new THREE.HemisphereLight(0xf7d0e4, 0x3a2a55, 0.45);
    this.scene.add(this.hemi);
    this.key = new THREE.DirectionalLight(0xfff0d0, 1.15);
    this.key.position.set(0, 8, -4);
    this.scene.add(this.key);
    this.wash = new THREE.PointLight(0x7eb6ff, 4, 22);
    this.wash.position.set(0, 2.2, 1);
    this.scene.add(this.wash);

    this._buildRoom();
    this._buildSeats();
    this.routeGroup = new THREE.Group();
    this.scene.add(this.routeGroup);
    this.actorGroup = new THREE.Group();
    this.scene.add(this.actorGroup);

    canvas.addEventListener("pointerdown", (e) => {
      this._drag = { x: e.clientX, y: e.clientY, yaw: this.yaw, pitch: this.pitch };
      canvas.setPointerCapture(e.pointerId);
    });
    canvas.addEventListener("pointermove", (e) => {
      if (!this._drag) return;
      this.yaw = this._drag.yaw - (e.clientX - this._drag.x) * 0.005;
      this.pitch = Math.max(-0.7, Math.min(0.45, this._drag.pitch - (e.clientY - this._drag.y) * 0.004));
    });
    const end = () => { this._drag = null; };
    canvas.addEventListener("pointerup", end);
    canvas.addEventListener("pointercancel", end);
  }

  _buildRoom() {
    const R = this.venue.hall.diameterM / 2;
    const floor = new THREE.Mesh(
      new THREE.CircleGeometry(R, 64),
      new THREE.MeshStandardMaterial({ color: 0xf3e6d4, roughness: 0.95 }),
    );
    floor.rotation.x = -Math.PI / 2;
    this.floor = floor;
    this.scene.add(floor);

    const wall = new THREE.Mesh(
      new THREE.CylinderGeometry(R, R, this.venue.hall.ceilingM, 64, 1, true),
      new THREE.MeshStandardMaterial({ color: 0x3a3158, side: THREE.BackSide, roughness: 1 }),
    );
    wall.position.y = this.venue.hall.ceilingM / 2;
    this.scene.add(wall);

    const deck = (rect, h, color) => {
      const [x0, y0, x1, y1] = rect;
      const a = toWorld(x0, y0, this.venue);
      const b = toWorld(x1, y1, this.venue);
      const mesh = new THREE.Mesh(
        new THREE.BoxGeometry(Math.abs(b.x - a.x), h, Math.abs(b.z - a.z)),
        new THREE.MeshStandardMaterial({ color, roughness: 0.72 }),
      );
      mesh.position.set((a.x + b.x) / 2, h / 2, (a.z + b.z) / 2);
      this.scene.add(mesh);
      return mesh;
    };
    deck(this.venue.stage.mainRectPx, this.venue.stage.mainHeightM, 0xe7d7b2);
    deck(this.venue.stage.thrustRectPx, this.venue.stage.thrustHeightM, 0xf0e2c0);
    deck(this.venue.stage.stepRectPx, this.venue.stage.stepHeightM, 0xf7ebcf);

    const rooms = this.venue.balcony.rooms;
    const br = R - 1.15;
    const geo = new THREE.BoxGeometry(1.5, 0.9, 0.7);
    const mat = new THREE.MeshStandardMaterial({ color: 0xcbb6e0, roughness: 0.8, transparent: true, opacity: 0.78 });
    for (let i = 0; i < rooms; i++) {
      const a = -Math.PI * 0.82 + (i / (rooms - 1)) * Math.PI * 1.64;
      const box = new THREE.Mesh(geo, mat);
      box.position.set(Math.sin(a) * br, this.venue.balcony.floorM, Math.cos(a) * br);
      box.lookAt(0, this.venue.balcony.floorM, 0);
      this.scene.add(box);
    }
    const rail = new THREE.Mesh(
      new THREE.TorusGeometry(br, 0.05, 8, 64, Math.PI * 1.7),
      new THREE.MeshStandardMaterial({ color: 0xf7e7f2 }),
    );
    rail.rotation.x = Math.PI / 2;
    rail.rotation.z = Math.PI * 0.15;
    rail.position.y = this.venue.balcony.floorM + 0.15;
    this.scene.add(rail);
  }

  _buildSeats() {
    const geo = new THREE.BoxGeometry(0.42, 0.36, 0.42);
    this.seatMeshes = new Map();
    this.headGeo = new THREE.SphereGeometry(this.venue.seating.headRadiusM, 12, 8);
    this.headMat = new THREE.MeshStandardMaterial({ color: 0x2c2740, roughness: 0.7 });
    this.heads = [];
    for (const seat of this.seats) {
      const mat = new THREE.MeshStandardMaterial({ color: TYPE_COLOR[seat.type] || 0xdddddd, roughness: 0.65 });
      const mesh = new THREE.Mesh(geo, mat);
      const p = toWorld(seat.px, seat.py, this.venue);
      const floor = seat.type === "PS" ? this.venue.seating.psPlatformM : 0;
      mesh.position.set(p.x, floor + 0.18, p.z);
      mesh.rotation.y = Math.atan2(toWorld(420, 180, this.venue).x - p.x, toWorld(420, 180, this.venue).z - p.z);
      if (seat.type === "PS") {
        const riser = new THREE.Mesh(
          new THREE.BoxGeometry(0.5, this.venue.seating.psPlatformM, 0.5),
          new THREE.MeshStandardMaterial({ color: 0xb9a6dc }),
        );
        riser.position.set(p.x, this.venue.seating.psPlatformM / 2, p.z);
        this.scene.add(riser);
      }
      this.scene.add(mesh);
      this.seatMeshes.set(seat.id, { mesh, mat, seat });
      const head = new THREE.Mesh(this.headGeo, this.headMat);
      head.visible = false;
      this.scene.add(head);
      this.heads.push({ head, seat });
    }
  }

  setSeat(seat) {
    this.seat = seat;
    for (const { mat, seat: s } of this.seatMeshes.values()) {
      mat.emissive = new THREE.Color(s.id === seat?.id ? 0xff8ab5 : 0x000000);
      mat.emissiveIntensity = s.id === seat?.id ? 0.55 : 0;
    }
    this._placeHeads();
  }

  setHeads(on) {
    this.showHeads = on;
    this._placeHeads();
  }

  resetLook() {
    this.yaw = 0;
    this.pitch = -0.08;
  }

  setLighting(keyHex, floorHex) {
    this.key.color.set(keyHex);
    this.wash.color.set(floorHex);
    if (this.floor) {
      this.floor.material.color.set(floorHex).lerp(new THREE.Color(0xf6efe6), 0.72);
    }
  }

  setRoutes(lines) {
    this.routeGroup.clear();
    for (const line of lines) {
      const pts = line.points.map(([px, py]) => {
        const p = toWorld(px, py, this.venue);
        return new THREE.Vector3(p.x, 0.04, p.z);
      });
      const geo = new THREE.BufferGeometry().setFromPoints(pts);
      const mat = new THREE.LineBasicMaterial({ color: line.color });
      this.routeGroup.add(new THREE.Line(geo, mat));
    }
  }

  setActors(actors) {
    const seen = new Set();
    for (const actor of actors) {
      seen.add(actor.id);
      let node = this._actors.get(actor.id);
      if (!node) {
        const color = new THREE.Color(actor.color);
        const mat = new THREE.MeshStandardMaterial({ color, emissive: color, emissiveIntensity: 0.25, roughness: 0.4 });
        const orb = new THREE.Mesh(new THREE.SphereGeometry(0.2, 18, 12), mat);
        const stem = new THREE.Mesh(
          new THREE.CylinderGeometry(0.06, 0.08, 1, 8),
          mat,
        );
        const label = this._label(actor.name, actor.color);
        const group = new THREE.Group();
        group.add(orb);
        group.add(stem);
        group.add(label);
        this.actorGroup.add(group);
        node = { group, orb, stem, label, mat };
        this._actors.set(actor.id, node);
      } else if (node._name !== actor.name) {
        node.group.remove(node.label);
        node.label.material.map.dispose();
        node.label.material.dispose();
        node.label = this._label(actor.name, actor.color);
        node.group.add(node.label);
      }
      node._name = actor.name;
      node.orb.position.set(actor.x, actor.y, actor.z);
      node.stem.scale.y = Math.max(0.2, actor.y - 0.15);
      node.stem.position.set(actor.x, (actor.y - 0.15) / 2, actor.z);
      node.label.position.set(actor.x, actor.y + 0.38, actor.z);
    }
    for (const [id, node] of this._actors) {
      node.group.visible = seen.has(id);
    }
  }

  _label(text, color) {
    const c = document.createElement("canvas");
    c.width = 320;
    c.height = 72;
    const g = c.getContext("2d");
    g.fillStyle = "rgba(255,255,255,0.94)";
    g.beginPath();
    g.roundRect(4, 8, 312, 56, 16);
    g.fill();
    g.fillStyle = color;
    g.font = "700 30px sans-serif";
    g.textAlign = "center";
    g.textBaseline = "middle";
    g.fillText(text, 160, 38);
    const tex = new THREE.CanvasTexture(c);
    const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthTest: false }));
    sprite.scale.set(1.35, 0.3, 1);
    return sprite;
  }

  _placeHeads() {
    const seat = this.seat;
    for (const item of this.heads) item.head.visible = false;
    if (!seat || !this.showHeads) return;
    const eye = toWorld(seat.px, seat.py, this.venue);
    const ahead = [];
    for (const item of this.heads) {
      if (item.seat.id === seat.id) continue;
      const p = toWorld(item.seat.px, item.seat.py, this.venue);
      if (p.z >= eye.z - 0.28) continue;
      if (Math.abs(p.x - eye.x) > 1.7) continue;
      ahead.push({ item, p });
    }
    ahead.sort((a, b) => b.p.z - a.p.z);
    for (const { item, p } of ahead.slice(0, 42)) {
      const floor = item.seat.type === "PS" ? this.venue.seating.psPlatformM : 0;
      item.head.position.set(p.x, floor + this.venue.seating.headCenterM, p.z);
      item.head.visible = true;
    }
  }

  render() {
    const w = this.canvas.clientWidth;
    const h = this.canvas.clientHeight;
    if (w < 2 || h < 2) return;
    if (this.canvas.width !== Math.floor(w * this.renderer.getPixelRatio())) {
      this.renderer.setSize(w, h, false);
    }
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    if (this.seat) {
      const p = toWorld(this.seat.px, this.seat.py, this.venue);
      const floor = this.seat.type === "PS" ? this.venue.seating.psPlatformM : 0;
      const eyeY = floor + this.venue.seating.eyeHeightM;
      const base = Math.atan2(-p.x, -4.2 - p.z);
      const yaw = base + this.yaw;
      const pitch = this.pitch;
      this.camera.position.set(p.x, eyeY, p.z);
      this.camera.lookAt(
        p.x + Math.sin(yaw) * Math.cos(pitch),
        eyeY + Math.sin(pitch),
        p.z + Math.cos(yaw) * Math.cos(pitch),
      );
    }
    this.renderer.render(this.scene, this.camera);
  }
}
