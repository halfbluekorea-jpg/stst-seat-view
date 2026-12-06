#!/usr/bin/env python3
"""Build public/data JSON from the seat-map redraw and the owner's route points.

Seat POSITIONS come from the green boxes on source.png (the same pixel space as
the route drawings). Seat NUMBERS are assigned along each row, seat 1 nearest
the center aisle, because glare on the December 2026 sign hid many digits.
Every generated number is marked approximate. Run from the repo root.
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SRC = Path("/agent/uploads/source_c900.png")
HEARTS = Path(
    "/agent/assets/a2b1376beb031d25a846890717a824265aebdde3245c724acc59f6f907047490.jpg"
)
OUT = ROOT / "public" / "data"

# Route waypoints in source.png pixels (841×611). Outer set is draw_routes_v3
# (the second PLUTO_PTS and the Chibi path that ends left of Moon). Inner set
# is draw_routes_inner_en.py. Moon is the v3 center-aisle out-and-back.
LEFT = (348, 238)
RIGHT = (494, 238)

URANUS = [
    LEFT, (310, 230), (270, 226), (230, 224), (190, 226), (155, 234),
    (132, 252), (126, 272), (125, 297), (125, 313), (128, 333), (134, 354),
    (152, 376), (172, 400), (192, 422), (204, 434), (218, 418), (240, 400),
    (262, 384), (284, 370), (304, 356), (314, 338), (318, 308), (324, 278),
    (334, 252), LEFT,
]
NEPTUNE = [
    LEFT, (346, 258), (340, 282), (336, 310), (332, 338), (324, 356),
    (308, 370), (286, 386), (264, 402), (242, 418), (222, 434), (210, 450),
    (218, 470), (230, 492), (254, 504), (280, 504), (310, 506), (338, 518),
    (364, 528), (390, 528), (410, 520), (420, 508), (420, 478), (420, 448),
    (420, 418), (424, 398), (444, 390), (468, 380), (492, 370), (512, 358),
    (520, 338), (524, 308), (526, 278), (518, 250), (506, 228), (498, 222),
]
PLUTO = [
    RIGHT, (530, 230), (570, 226), (610, 224), (650, 228), (680, 236),
    (692, 252), (688, 272), (688, 300), (688, 324), (684, 350), (672, 378),
    (654, 404), (640, 422), (624, 426), (608, 414), (588, 398), (568, 382),
    (548, 368), (530, 354), (522, 336), (518, 308), (514, 278), (506, 254),
    RIGHT,
]
SATURN = [
    RIGHT, (496, 258), (504, 282), (510, 310), (516, 338), (524, 356),
    (538, 370), (558, 386), (578, 402), (598, 418), (618, 432), (630, 448),
    (618, 470), (604, 492), (580, 504), (554, 504), (526, 506), (498, 518),
    (472, 528), (446, 528), (426, 520), (412, 508), (412, 478), (412, 448),
    (412, 418), (408, 398), (388, 390), (364, 380), (340, 370), (322, 358),
    (318, 338), (314, 308), (316, 278), (326, 254), LEFT,
]
CHIBI = [
    RIGHT, (504, 260), (512, 286), (518, 316), (522, 344), (536, 360),
    (556, 376), (576, 392), (596, 410), (616, 428), (628, 444), (620, 472),
    (602, 496), (582, 506), (546, 506), (516, 514), (416, 524), (390, 532),
    (362, 534), (334, 522), (306, 506), (276, 506), (248, 506), (224, 494),
    (210, 470), (206, 450), (220, 432), (242, 416), (264, 400), (286, 384),
    (306, 370), (322, 358), (336, 360), (356, 370), (378, 378), (398, 376),
    (404, 366),
]
MOON = [
    (416, 356), (417.5, 378), (417.5, 400), (417, 424), (417, 448), (417, 472),
    (417.5, 498), (417.5, 512), (416, 519), (414.5, 512), (414.5, 498),
    (415, 472), (415, 448), (415, 424), (414.5, 400), (414.5, 378), (416, 356),
]
JUPITER = [
    (296, 205), (296, 222), (300, 236), (310, 258), (318, 286), (322, 314),
    (326, 338), (330, 352), (348, 368), (370, 380), (394, 386), (419, 388),
    (444, 386), (468, 380), (490, 368), (508, 350), (516, 328), (520, 300),
    (520, 275), (518, 255), (508, 244), (494, 238),
]
MARS = [
    (500, 292), (506, 310), (510, 332), (508, 350), (496, 362), (470, 366),
    (444, 366), (419, 366), (394, 366), (368, 366), (344, 358), (330, 346),
    (322, 328), (320, 300), (322, 275), (336, 252), (353, 236),
]
MERCURY = [
    (542, 185), (560, 198), (590, 214), (630, 226), (660, 230), (682, 236),
    (684, 270), (684, 300), (684, 340), (678, 380), (660, 412), (640, 432),
    (624, 442), (590, 410), (560, 382), (530, 360), (512, 348), (506, 328),
    (504, 300), (504, 270), (500, 250), (494, 238),
]
VENUS = [
    (357, 278), (340, 298), (320, 328), (298, 356), (274, 384), (250, 410),
    (228, 428), (201, 442),
]
# The drawing has a return arrow on the same line.
VENUS = VENUS + list(reversed(VENUS[:-1]))


def pts(seq):
    return [[round(float(p[0]), 1), round(float(p[1]), 1)] for p in seq]


def detect_seats():
    src = np.array(Image.open(SRC).convert("RGB"))
    r, g, b = src[:, :, 0].astype(int), src[:, :, 1].astype(int), src[:, :, 2].astype(int)
    green = ((g > 130) & (g > r + 30) & (g > b + 20) & (r < 140)).astype(np.uint8) * 255
    n, _labels, stats, cents = cv2.connectedComponentsWithStats(green, 8)
    seats = []
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if area < 25 or w < 4 or h < 4 or w > 48 or h > 36:
            continue
        seats.append(
            {
                "cx": float(cents[i][0]),
                "cy": float(cents[i][1]),
                "w": int(w),
                "h": int(h),
                "area": int(area),
            }
        )
    return seats


def _peaks(values, bin_w=5, min_sep=16):
    values = np.asarray(values, dtype=float)
    if len(values) == 0:
        return []
    lo, hi = float(values.min()), float(values.max())
    edges = np.arange(lo - bin_w, hi + bin_w * 3, bin_w)
    hist, _ = np.histogram(values, bins=edges)
    smooth = np.convolve(hist, np.ones(3) / 3, mode="same")
    centers = (edges[:-1] + edges[1:]) / 2
    found = []
    for i in range(1, len(smooth) - 1):
        if smooth[i] < 0.8 or smooth[i] < smooth[i - 1] or smooth[i] < smooth[i + 1]:
            continue
        if found and centers[i] - found[-1] < min_sep:
            if smooth[i] > smooth[int(round((found[-1] - centers[0]) / bin_w))]:
                found[-1] = float(centers[i])
            continue
        found.append(float(centers[i]))
    return found or [float(np.median(values))]


def _block_of(cx, cy):
    if cx < 200:
        return "A", True
    if cx > 645:
        return "D", True
    ang = float(np.arctan2(cx - 420.0, cy - 200.0))
    if ang < -0.50:
        return "A", False
    if ang < -0.04:
        return "B", False
    if ang < 0.50:
        return "C", False
    return "D", False


def assign(raw):
    """Rows are arcs. Seat 1 in each row is the end nearest the center aisle."""
    ox, oy = 420.0, 90.0
    for s in raw:
        s["block"], s["side"] = _block_of(s["cx"], s["cy"])
        s["ang"] = float(np.arctan2(s["cx"] - 420.0, s["cy"] - 200.0))
        s["rad"] = float(np.hypot(s["cx"] - ox, s["cy"] - oy))

    out = []
    for block in "ABCD":
        group = [s for s in raw if s["block"] == block]
        fan = [s for s in group if not s["side"]]
        side = [s for s in group if s["side"]]
        coord = [s["rad"] for s in fan] or [0]
        peaks = _peaks(coord)
        bands = {i: [] for i in range(len(peaks))}
        for s in fan:
            bands[int(np.argmin([abs(s["rad"] - p) for p in peaks]))].append(s)
        order = sorted(bands, key=lambda i: peaks[i])
        rows = [bands[i] for i in order if bands[i]]
        # Side file joins the nearest fan row, or a new outer row if it sits past them.
        for s in side:
            if not rows:
                rows.append([s])
                continue
            means = [float(np.mean([p["cy"] for p in row])) for row in rows]
            j = int(np.argmin([abs(s["cy"] - m) for m in means]))
            if s["cy"] > means[-1] + 28:
                rows.append([s])
            else:
                rows[j].append(s)
        for ri, band in enumerate(rows, start=1):
            band.sort(key=lambda s: abs(s["ang"]))
            outer = ri >= len(rows) - 1 and any(s["cy"] > 500 or s["side"] for s in band)
            for ni, s in enumerate(band, start=1):
                sofa = (s["cy"] > 505 and ri >= len(rows) - 1) or (s["side"] and s["cy"] > 400 and ri >= len(rows) - 1)
                premium = (not sofa) and (not s["side"]) and ri <= 2
                kind = "PS" if sofa else ("P" if premium else "S")
                out.append(
                    {
                        "id": f"{block}-{ri}-{ni}",
                        "block": block,
                        "row": ri,
                        "number": ni,
                        "type": kind,
                        "px": round(s["cx"], 1),
                        "py": round(s["cy"], 1),
                        "approx": True,
                        "side": bool(s["side"]),
                    }
                )
    return out


def heart_starts():
    """Color blobs on the owner's heart map, same 841×611 pixel space."""
    if not HEARTS.exists():
        return {}
    src = np.array(Image.open(SRC).convert("RGB"))
    hearts = np.array(Image.open(HEARTS).convert("RGB"))
    diff = np.abs(src.astype(int) - hearts.astype(int)).sum(axis=2)
    mask = (diff > 70).astype(np.uint8) * 255
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, labels, stats, cents = cv2.connectedComponentsWithStats(mask, 8)
    found = []
    for i in range(1, n):
        area = int(stats[i, cv2.CC_STAT_AREA])
        if area < 40 or area > 2000:
            continue
        cx, cy = float(cents[i][0]), float(cents[i][1])
        ys, xs = np.where(labels == i)
        col = hearts[ys, xs].astype(int)
        # Ignore near-white background that leaked into the mask.
        sat = col.max(axis=1) - col.min(axis=1)
        keep = sat > 25
        if keep.sum() < 15:
            continue
        mean = col[keep].mean(axis=0)
        found.append((cx, cy, mean, area))
    return found


CHAR = {
    "valcia": {"ko": "퀸 발시아", "ja": "クイーン・ヴァルシア", "color": "#C5C7D1", "group": "other"},
    "tuxedo": {"ko": "턱시도 가면", "ja": "タキシード仮面", "color": "#242428", "group": "other"},
    "moon": {"ko": "세일러 문", "ja": "セーラームーン", "color": "#F2B705", "group": "inner"},
    "chibi": {"ko": "치비문", "ja": "ちびムーン", "color": "#FF69B4", "group": "outer"},
    "mercury": {"ko": "머큐리", "ja": "マーキュリー", "color": "#3FA9F5", "group": "inner"},
    "mars": {"ko": "마스", "ja": "マーズ", "color": "#D7263D", "group": "inner"},
    "jupiter": {"ko": "쥬피터", "ja": "ジュピター", "color": "#2E9E44", "group": "inner"},
    "venus": {"ko": "비너스", "ja": "ヴィーナス", "color": "#F28C28", "group": "inner"},
    "uranus": {"ko": "우라누스", "ja": "ウラヌス", "color": "#153A6B", "group": "outer"},
    "neptune": {"ko": "넵튠", "ja": "ネプチューン", "color": "#0B848A", "group": "outer"},
    "pluto": {"ko": "플루토", "ja": "プルート", "color": "#8B1A32", "group": "outer"},
    "saturn": {"ko": "새턴", "ja": "サターン", "color": "#6C2B8F", "group": "outer"},
}


def performer(pid, points, keys, confidence, note_ko, note_ja, start=None):
    meta = CHAR[pid]
    item = {
        "id": pid,
        "name": {"ko": meta["ko"], "ja": meta["ja"]},
        "color": meta["color"],
        "group": meta["group"],
        "points": pts(points),
        "keys": keys,
        "confidence": confidence,
        "note": {"ko": note_ko, "ja": note_ja},
    }
    if start is not None:
        item["start"] = [round(start[0], 1), round(start[1], 1)]
    return item


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    seats = assign(detect_seats())
    by_block = {}
    for s in seats:
        by_block.setdefault(s["block"], []).append(s)
    print("seats", len(seats))
    for b, rows in by_block.items():
        rs = {}
        for s in rows:
            rs.setdefault(s["row"], []).append(s["type"])
        desc = ", ".join(f"r{k}:{len(v)}({''.join(sorted(set(v)))})" for k, v in sorted(rs.items()))
        print(f"  {b} {desc}")

    hearts = heart_starts()
    print("hearts", len(hearts))
    for cx, cy, mean, area in sorted(hearts, key=lambda h: (h[1], h[0])):
        print(f"  ({cx:.0f},{cy:.0f}) rgb={mean.astype(int).tolist()} a={area}")

    # Measured on the heart map (see mappingNotes). Stage-green sits in the
    # outer cluster, so it is Neptune; the D-corner green is Jupiter.
    starts = {
        "valcia": (420, 184),
        "pluto": (400, 216),
        "uranus": (441, 216),
        "saturn": (400, 249),
        "neptune": (441, 248),
        "venus": (331, 271),
        "jupiter": (513, 270),
        "mars": (340, 343),
        "mercury": (500, 342),
        "chibi": (393, 379),
        "moon": (425, 386),
        "tuxedo": (458, 382),
    }

    def loop(there):
        return there + list(reversed(there[:-1]))

    def timed(samples):
        """(t, x, y) snapshots become a polyline and length-based keys."""
        pts = [(s[1], s[2]) for s in samples]
        cum = [0.0]
        for i in range(1, len(pts)):
            cum.append(cum[-1] + float(np.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])))
        total = cum[-1] or 1.0
        keys = [{"t": int(s[0]), "u": round(cum[i] / total, 4)} for i, s in enumerate(samples)]
        return pts, keys

    # Cosmic Dance, from the 2F balcony video. Points go out and back once;
    # the key lists run that trip twice. Viewer's left is the A side.
    # Outer guardians leave the frame on the side walks, so the far end is
    # the last point still on the drawing, not a confirmed seat.
    cosmic = {
        "valcia": loop([(420, 184), (348, 230), (250, 245), (170, 290), (140, 350), (155, 410)]),
        "pluto": loop([(400, 190), (348, 230), (240, 250), (160, 300), (135, 360), (155, 420)]),
        "saturn": loop([(370, 200), (330, 245), (210, 280), (145, 330), (140, 400)]),
        "uranus": loop([(441, 190), (494, 230), (580, 250), (670, 300), (695, 370)]),
        "neptune": loop([(500, 205), (530, 250), (620, 280), (675, 340), (685, 410)]),
        "venus": loop([(300, 200), (331, 271), (325, 340), (335, 375)]),
        "mars": loop([(360, 205), (345, 300), (325, 365)]),
        "jupiter": loop([(530, 200), (513, 270), (530, 340), (520, 375)]),
        "mercury": loop([(470, 205), (500, 310), (525, 370)]),
        "moon": loop([(420, 185), (418, 280), (416, 362)]),
        "chibi": loop([(400, 195), (400, 290), (400, 370)]),
        "tuxedo": loop([(420, 160), (420, 230), (420, 280)]),
    }

    # Moonlight / Brilliant Justice: fan-report shapes, not frame-traced.
    d_front = [
        (494, 238), (560, 280), (640, 340), (675, 410), (640, 470),
        (520, 430), (420, 400), (340, 395),
    ]
    d_back = [
        (494, 238), (620, 300), (680, 360), (660, 430), (640, 490),
        (520, 520), (400, 525), (280, 500),
    ]
    a_spur = [(300, 400), (230, 380), (210, 340)]

    star_keys = [
        {"t": 0, "u": 0},
        {"t": 30, "u": 0},
        {"t": 78, "u": 1},
        {"t": 128, "u": 1},
    ]
    # Two descents. u=1 is the far point of an out-and-back polyline.
    cosmic_a_side = [
        {"t": 0, "u": 0}, {"t": 75, "u": 0}, {"t": 83, "u": 1}, {"t": 96, "u": 0},
        {"t": 140, "u": 0}, {"t": 146, "u": 1}, {"t": 153, "u": 0}, {"t": 177, "u": 0},
    ]
    cosmic_d_side = [
        {"t": 0, "u": 0}, {"t": 75, "u": 0}, {"t": 82, "u": 1}, {"t": 95, "u": 0},
        {"t": 140, "u": 0}, {"t": 145, "u": 1}, {"t": 152, "u": 0}, {"t": 177, "u": 0},
    ]
    cosmic_thrust = [
        {"t": 0, "u": 0}, {"t": 60, "u": 0}, {"t": 78, "u": 1}, {"t": 105, "u": 0},
        {"t": 135, "u": 1}, {"t": 165, "u": 0}, {"t": 177, "u": 0},
    ]
    cosmic_tip = [
        {"t": 0, "u": 0}, {"t": 73, "u": 0}, {"t": 76, "u": 1}, {"t": 103, "u": 0},
        {"t": 132, "u": 0}, {"t": 137, "u": 1}, {"t": 143, "u": 0}, {"t": 177, "u": 0},
    ]
    cosmic_tuxedo = [
        {"t": 0, "u": 0}, {"t": 75, "u": 0}, {"t": 77, "u": 1}, {"t": 90, "u": 0}, {"t": 177, "u": 0},
    ]
    moon_keys = [
        {"t": 0, "u": 0},
        {"t": 26, "u": 0},
        {"t": 52, "u": 1},
        {"t": 70, "u": 0},
        {"t": 88, "u": 0},
        {"t": 112, "u": 1},
        {"t": 130, "u": 0},
        {"t": 142, "u": 0},
    ]
    bj_intro = [
        {"t": 0, "u": 0},
        {"t": 12, "u": 0},
        {"t": 32, "u": 0.45},
        {"t": 48, "u": 0.45},
        {"t": 78, "u": 1},
        {"t": 110, "u": 0.2},
        {"t": 150, "u": 0.2},
        {"t": 185, "u": 1},
        {"t": 215, "u": 0},
        {"t": 250, "u": 0},
    ]

    star_note = (
        "동선 그림(아이노 스타샤인)의 좌표. 객석에 내려간 시각은 무대 카메라에 통로가 거의 안 보여 대략 0:30–1:18로 맞춰 두었습니다.",
        "ルート図の座標です。客席に降りた時刻は舞台カメラでは通路がほとんど見えず、おおよそ0:30–1:18に置いています。",
    )
    cosmic_note_a = (
        "2층 영상: 1:15와 2:20에 플루토·새턴이 객석에서 보아 왼쪽(A측) 계단으로 내려 바깥 통로로 나갔다가 1:36, 2:33에 돌아옵니다. 통로 끝은 화면 밖이라 어디까지인지는 추정입니다.",
        "2階映像: 1:15と2:20にプルートとサターンが客席から見て左（A側）の階段を降り、1:36と2:33に戻ります。通路の先はフレーム外なので、どこまでかは推定です。",
    )
    cosmic_note_d = (
        "2층 영상: 1:15와 2:20에 우라누스·넵튠이 객석에서 보아 오른쪽(D측) 계단으로 내려 1:22·2:25에 화면 밖으로 나갔다가 1:35, 2:32에 돌아옵니다. 통로 끝은 추정입니다.",
        "2階映像: 1:15と2:20にウラヌスとネプチューンが客席から見て右（D側）の階段を降り、1:22と2:25にフレーム外へ出て1:35と2:32に戻ります。通路の先は推定です。",
    )
    cosmic_note_thrust = (
        "2층 영상: 1:00에 돌출 쪽으로 나왔다가 1:18에는 돌출 양쪽 계단 위에서 춤추고 1:45에 본무대로 돌아옵니다. 2:15에 다시 돌출 기슭으로 퍼집니다. 객석 깊은 통로까지는 내려가지 않습니다.",
        "2階映像: 1:00に花道へ出て1:18には花道両脇の段で踊り、1:45に本舞台へ戻ります。2:15に再び花道の付け根へ広がります。客席の奥の通路までは降りていません。",
    )
    cosmic_note_tip = (
        "2층 영상: 1:13과 2:12에 돌출 중앙을 걸어 1:16에 끝이 가장 가깝고, 1:43과 2:23에 본무대로 돌아옵니다.",
        "2階映像: 1:13と2:12に花道の中央を歩き、1:16に先端が最も近く、1:43と2:23に本舞台へ戻ります。",
    )
    valcia_note = (
        "작성자 포스트에는 코즈믹 댄스에서 발시아가 A블록 계단을 쓴다고 되어 있습니다. 2층 영상 패스에서는 발시아를 따로 따라가지 못해, A측 하강과 같은 시각에 맞춰 두었습니다. 멈춘 자리는 추정입니다.",
        "投稿ではコズミックダンスでヴァルシアがAブロックの階段を使うとあります。2階映像ではヴァルシアを個別に追えていないので、A側の降下と同じ時刻に置いています。止まった位置は推定です。",
    )
    tuxedo_note = (
        "2층 영상: 대부분 본무대 중앙에 있고, 1:17 무렵 돌출 안쪽만 잠깐 밟습니다.",
        "2階映像: ほとんど本舞台の中央にいて、1:17頃に花道の奥を少し踏むだけです。",
    )
    moon_note = (
        "1기 관람 후기(2026-05, 아메바 블로그)의 D블록 옆 하강 → 소파석 손인사 → 맨 앞 통로. 3기 확인 전이라 추정입니다. 후렴으로 보이는 큰 소리 구간에 맞춰 두었습니다.",
        "1期の観覧記（2026-05）にあるDブロック脇からの降下、ソファ席への手振り、最前列通路。3期では未確認の推定です。サビと思われる大きな音の区間に合わせています。",
    )
    ura_moon_note = (
        "같은 후기에 우라누스·넵튠이 A블록 쪽으로도 조금 온다고 되어 있습니다. 추정입니다.",
        "同じ観覧記に、ウラヌスとネプチューンがAブロック側へも少し来るとあります。推定です。",
    )
    bj_inner_note = (
        "분석 영상 0:00은 돌출 앞. 0:12–0:28에 앞줄을 가로질러 본무대로 올라가고, 0:40에는 무대 위입니다. 2:00 이후는 돌출 대형입니다. 점과 점 사이는 직선입니다.",
        "解析動画の0:00は花道の前。0:12–0:28に最前列を横切って本舞台へ上がり、0:40にはステージ上です。2:00以降は花道の隊形です。点と点の間は直線です。",
    )
    bj_moon_note = (
        "0:00 돌출 끝, 0:40 본무대, 1:44 돌출 앞오른쪽(객석 쪽), 2:40 돌출, 3:00 돌출 중앙.",
        "0:00は花道の先端、0:40は本舞台、1:44は花道の前右（客席側）、2:40は花道、3:00は花道の中央。",
    )
    bj_chibi_note = (
        "0:00 돌출 끝. 1:44에는 본무대 뒤쪽 일렬, 2:40 돌출 위, 3:00 본무대 쪽. 깊은 객석 통로는 확인되지 않았습니다.",
        "0:00は花道の先端。1:44は本舞台奥の一列、2:40は花道の上、3:00は本舞台側。客席の奥の通路は確認できませんでした。",
    )
    bj_saturn_note = (
        "0:00 돌출 왼쪽 통로. 0:24–0:56 A측 통로에 있습니다. 객석 호 안으로 들어가 몇 열인지는 불명확합니다. 1:44 본무대 뒤, 3:00 A측 어깨.",
        "0:00は花道の左通路。0:24–0:56はA側の通路。客席の弧の中に入り何列かは不明です。1:44は本舞台奥、3:00はA側の肩。",
    )
    bj_outer_note = (
        "0:00 D측 어깨. 0:16–0:20 D측으로 내려갑니다. 통로 끝의 열 번호는 불명확합니다. 1:44 본무대 뒤 일렬, 3:00 돌출 모서리 또는 D측 어깨.",
        "0:00はD側の肩。0:16–0:20にD側へ降ります。通路の先の列番号は不明です。1:44は本舞台奥の一列、3:00は花道の角またはD側の肩。",
    )
    bj_pluto_note = (
        "0:00 A측 어깨. 이후 상당 시간은 본무대·돌출 위이고, 3:00 돌출 오른쪽 아래. 깊은 객석 경로는 확인되지 않았습니다.",
        "0:00はA側の肩。その後の多くは本舞台と花道の上で、3:00は花道の右下。客席の奥の経路は確認できませんでした。",
    )
    bj_tuxedo_note = (
        "2:40 돌출 끝에 흰색 가면 표식이 보이고, 3:00에는 치비문과 함께 본무대 쪽으로 올라가 있습니다. 그 전은 도표에서 분리하지 못했습니다.",
        "2:40に花道の先端へ白い仮面の印が見え、3:00にはちびムーンと本舞台側へ上がっています。それ以前は図から分離できませんでした。",
    )
    stage_only = (
        "이 곡에서 이 멤버의 객석 하강은 확인된 자료가 없습니다. 무대 위 위치로만 둡니다.",
        "この曲でこのメンバーの客降りを確認できる資料がありません。ステージ上の位置だけにしています。",
    )

    scenes = [
        {
            "id": "starshine",
            "title": {"ko": "아이노 스타샤인", "ja": "愛のStarshine"},
            "durationSec": 128,
            "audioExpect": "128초. 0:00이 곡의 시작인 파일을 기준으로 타임라인을 맞췄습니다.",
            "status": "routes-drawn",
            "statusLabel": {
                "ko": "동선은 작성자가 그린 최종 그림. 시각은 대략.",
                "ja": "動線は投稿者の確定図。時刻はおおよそ。",
            },
            "lighting": [
                {"t": 0, "key": "#b48cff", "floor": "#6a3d9a"},
                {"t": 44, "key": "#ffd56a", "floor": "#c9842a"},
                {"t": 58, "key": "#ff8ec8", "floor": "#a33d78"},
                {"t": 128, "key": "#d7b0ff", "floor": "#6d4d93"},
            ],
            "performers": [
                performer("uranus", URANUS, star_keys, "path-confirmed-timing-approx", *star_note),
                performer("neptune", NEPTUNE, star_keys, "path-confirmed-timing-approx", *star_note),
                performer("pluto", PLUTO, star_keys, "path-confirmed-timing-approx", *star_note),
                performer("saturn", SATURN, star_keys, "path-confirmed-timing-approx", *star_note),
                performer("chibi", CHIBI, star_keys, "path-confirmed-timing-approx", *star_note),
                performer("moon", MOON, star_keys, "path-confirmed-timing-approx", *star_note),
                performer("jupiter", JUPITER, star_keys, "path-confirmed-timing-approx", *star_note),
                performer("mars", MARS, star_keys, "path-confirmed-timing-approx", *star_note),
                performer("mercury", MERCURY, star_keys, "path-confirmed-timing-approx", *star_note),
                performer("venus", VENUS, star_keys, "path-confirmed-timing-approx", *star_note),
            ],
        },
        {
            "id": "cosmic",
            "title": {"ko": "코즈믹 댄스", "ja": "コズミックダンス"},
            "durationSec": 177,
            "audioExpect": "177초. 2층 직캠(0:00이 곡 시작)을 기준으로 맞췄습니다.",
            "status": "partial",
            "statusLabel": {
                "ko": "2층 영상으로 두 번 하강(약 1:13, 2:12)을 맞춤. 통로 끝은 화면 밖.",
                "ja": "2階映像で2回の降下（約1:13、2:12）を合わせた。通路の先はフレーム外。",
            },
            "lighting": [
                {"t": 0, "key": "#b48cff", "floor": "#4a2d78"},
                {"t": 4, "key": "#7eb6ff", "floor": "#2450a0"},
                {"t": 18, "key": "#5fd0c8", "floor": "#1c6a72"},
                {"t": 21, "key": "#3a62e0", "floor": "#c9842a"},
                {"t": 50, "key": "#6a78d0", "floor": "#2a3068"},
                {"t": 58, "key": "#f4f7ff", "floor": "#3a4a88"},
                {"t": 95, "key": "#ff7ad9", "floor": "#a02878"},
                {"t": 105, "key": "#4a6ad0", "floor": "#1c2858"},
                {"t": 119, "key": "#ff8ec8", "floor": "#c8b0ff"},
                {"t": 123, "key": "#3dffa0", "floor": "#1a6a40"},
                {"t": 137, "key": "#2ee06a", "floor": "#146838"},
                {"t": 140, "key": "#3a62e0", "floor": "#243068"},
                {"t": 161, "key": "#1a2040", "floor": "#121628"},
            ],
            "performers": [
                performer("valcia", cosmic["valcia"], cosmic_a_side, "post-timed-with-video", *valcia_note, starts["valcia"]),
                performer("pluto", cosmic["pluto"], cosmic_a_side, "video-side-confirmed-end-offcamera", *cosmic_note_a, starts["pluto"]),
                performer("saturn", cosmic["saturn"], cosmic_a_side, "video-side-confirmed-end-offcamera", *cosmic_note_a, starts["saturn"]),
                performer("uranus", cosmic["uranus"], cosmic_d_side, "video-side-confirmed-end-offcamera", *cosmic_note_d, starts["uranus"]),
                performer("neptune", cosmic["neptune"], cosmic_d_side, "video-side-confirmed-end-offcamera", *cosmic_note_d, starts["neptune"]),
                performer("venus", cosmic["venus"], cosmic_thrust, "video-thrust-steps", *cosmic_note_thrust, starts["venus"]),
                performer("mars", cosmic["mars"], cosmic_thrust, "video-thrust-steps", *cosmic_note_thrust, starts["mars"]),
                performer("jupiter", cosmic["jupiter"], cosmic_thrust, "video-thrust-steps", *cosmic_note_thrust, starts["jupiter"]),
                performer("mercury", cosmic["mercury"], cosmic_thrust, "video-thrust-steps", *cosmic_note_thrust, starts["mercury"]),
                performer("moon", cosmic["moon"], cosmic_tip, "video-thrust-tip", *cosmic_note_tip, starts["moon"]),
                performer("chibi", cosmic["chibi"], cosmic_tip, "video-thrust-tip", *cosmic_note_tip, starts["chibi"]),
                performer("tuxedo", cosmic["tuxedo"], cosmic_tuxedo, "video-stage-anchor", *tuxedo_note, starts["tuxedo"]),
            ],
        },
        {
            "id": "moonlight",
            "title": {"ko": "문라이트 전설", "ja": "ムーンライト伝説"},
            "durationSec": 142,
            "audioExpect": "142초. 제공된 moonlight_densetsu.m4a(0:00이 곡 시작) 기준.",
            "status": "estimated",
            "statusLabel": {
                "ko": "동선 추정 / 자료 모집 중 (1기 후기)",
                "ja": "動線は推定 / 情報募集中（1期の観覧記）",
            },
            "lighting": [
                {"t": 0, "key": "#d7e6ff", "floor": "#3a4e86"},
                {"t": 28, "key": "#fff2b0", "floor": "#6a78c4"},
                {"t": 70, "key": "#d7e6ff", "floor": "#3a4e86"},
                {"t": 90, "key": "#fff2b0", "floor": "#6a78c4"},
            ],
            "performers": [
                performer("moon", loop(d_front), moon_keys, "fan-report-period1", *moon_note),
                performer("mercury", loop(d_front), moon_keys, "fan-report-period1", *moon_note),
                performer("mars", loop(d_front), moon_keys, "fan-report-period1", *moon_note),
                performer("jupiter", loop(d_front), moon_keys, "fan-report-period1", *moon_note),
                performer("venus", loop(d_front), moon_keys, "fan-report-period1", *moon_note),
                performer("uranus", loop(d_front + a_spur), moon_keys, "fan-report-period1", *ura_moon_note),
                performer("neptune", loop(d_front + a_spur), moon_keys, "fan-report-period1", *ura_moon_note),
                performer("chibi", [(400, 200), (410, 230), (400, 200)], [{"t": 0, "u": 0}, {"t": 142, "u": 0}], "no-aisle-report", *stage_only),
                performer("pluto", [(450, 190), (460, 220), (450, 190)], [{"t": 0, "u": 0}, {"t": 142, "u": 0}], "no-aisle-report", *stage_only),
                performer("saturn", [(370, 190), (360, 220), (370, 190)], [{"t": 0, "u": 0}, {"t": 142, "u": 0}], "no-aisle-report", *stage_only),
                performer("tuxedo", [(430, 160), (420, 210), (430, 160)], [{"t": 0, "u": 0}, {"t": 40, "u": 1}, {"t": 142, "u": 1}], "on-stage-formation", "후기·칼럼에 무대 위에서 세일러 문과 마주서는 대형이 있습니다. 객석 하강은 적혀 있지 않습니다.", "観覧記とコラムに、ステージ上でセーラームーンと向き合う隊形があります。客降りは書かれていません。"),
            ],
        },
        {
            "id": "brilliant",
            "title": {"ko": "브릴리언트 저스티스", "ja": "Brilliant Justice"},
            "durationSec": 250,
            "audioExpect": "250초 음원(brilliant_justice.m4a)과 230초 분석 영상. 영상에는 소리가 없고 첫 프레임이 이미 공연 대형이므로 시작 오프셋은 0초입니다. 230초 이후 20초는 영상 밖이라 마지막 대형을 유지합니다.",
            "status": "video-formation",
            "statusLabel": {
                "ko": "분석 영상으로 대형·초반 하강 확인. 통로가 닿는 열 번호만 대략.",
                "ja": "解析動画で隊形と序盤の降下を確認。通路が届く列番号だけ概算。",
            },
            "lighting": [
                {"t": 0, "key": "#9ecbff", "floor": "#243878"},
                {"t": 28, "key": "#c9a6ff", "floor": "#5a2d78"},
                {"t": 56, "key": "#ff8b8b", "floor": "#7a2848"},
                {"t": 120, "key": "#b9d7ff", "floor": "#24406e"},
                {"t": 160, "key": "#ffd0ea", "floor": "#6a3058"},
                {"t": 200, "key": "#9ecbff", "floor": "#1d3c72"},
            ],
            "performers": [
                performer("mars", *timed([
                    (0, 479, 365), (16, 360, 430), (24, 330, 190), (40, 355, 160),
                    (72, 360, 165), (120, 330, 390), (160, 360, 340), (180, 360, 200), (250, 360, 200),
                ]), "video-front-sweep", *bj_inner_note),
                performer("venus", *timed([
                    (0, 502, 328), (16, 390, 390), (26, 300, 200), (40, 340, 165),
                    (72, 470, 160), (120, 510, 380), (160, 470, 320), (180, 500, 200), (250, 500, 200),
                ]), "video-front-sweep", *bj_inner_note),
                performer("mercury", *timed([
                    (0, 354, 370), (16, 420, 390), (27, 380, 175), (40, 404, 145),
                    (72, 430, 230), (104, 530, 260), (120, 430, 250), (160, 470, 340),
                    (180, 380, 300), (250, 380, 300),
                ]), "video-front-sweep", *bj_inner_note),
                performer("jupiter", *timed([
                    (0, 327, 346), (18, 500, 340), (27, 520, 185), (40, 470, 160),
                    (72, 400, 230), (120, 340, 210), (160, 400, 280), (180, 480, 300), (250, 480, 300),
                ]), "video-front-sweep", *bj_inner_note),
                performer("moon", *timed([
                    (0, 423, 385), (28, 410, 300), (40, 420, 155), (104, 510, 380),
                    (160, 420, 330), (180, 420, 250), (250, 420, 250),
                ]), "video-tip-and-stage", *bj_moon_note),
                performer("chibi", *timed([
                    (0, 400, 385), (104, 430, 165), (160, 420, 200), (180, 420, 145), (250, 420, 145),
                ]), "video-stage-thrust", *bj_chibi_note),
                performer("saturn", *timed([
                    (0, 315, 302), (24, 210, 420), (56, 220, 400), (104, 390, 165),
                    (160, 340, 250), (180, 250, 160), (250, 250, 160),
                ]), "video-A-aisle-depth-approx", *bj_saturn_note),
                performer("uranus", *timed([
                    (0, 516, 260), (20, 640, 300), (40, 530, 165), (104, 360, 160),
                    (160, 400, 230), (180, 340, 360), (250, 340, 360),
                ]), "video-D-shoulder-depth-approx", *bj_outer_note),
                performer("neptune", *timed([
                    (0, 525, 249), (16, 620, 320), (40, 500, 165), (104, 500, 165),
                    (160, 500, 250), (180, 580, 160), (250, 580, 160),
                ]), "video-D-shoulder-depth-approx", *bj_outer_note),
                performer("pluto", *timed([
                    (0, 306, 250), (40, 360, 170), (104, 540, 160), (160, 430, 210),
                    (180, 500, 360), (250, 500, 360),
                ]), "video-stage-formation", *bj_pluto_note),
                performer("tuxedo", *timed([
                    (0, 420, 170), (150, 420, 170), (160, 416, 370), (180, 440, 145), (250, 440, 145),
                ]), "video-late-entrance", *bj_tuxedo_note),
            ],
        },
    ]

    mapping = {
        "ko": "코즈믹 댄스 하트 지도. 초록 하트 둘은 쥬피터와 넵튠입니다. 무대 위 외부 전사 무리에 있는 초록을 넵튠, D측 안쪽 모서리 초록을 쥬피터로 두었습니다. 시작 무렵 2층 영상에서 초록 스커트(쥬피터)가 객석에서 보아 오른쪽(D측)에 있습니다. 남색에 가까운 하트는 우라누스입니다. 갈색 플루토, 보라 새턴, 노랑 비너스, 불꽃 마스, 하늘 머큐리, 분홍 치비문, 초승달 세일러 문, 은색 퀸 발시아, 검은색 턱시도 가면.",
        "ja": "コズミックダンスのハート図。緑のハート二つはジュピターとネプチューンです。ステージ上の外部戦士の並びにある緑をネプチューン、D側の内側の角の緑をジュピターにしました。開始付近の2階映像で緑のスカート（ジュピター）は客席から見て右（D側）にいます。濃い青のハートはウラヌスです。茶がプルート、紫がサターン、黄がヴィーナス、炎がマーズ、水色がマーキュリー、ピンクがちびムーン、三日月がセーラームーン、銀がクイーン・ヴァルシア、黒がタキシード仮面。",
    }

    scenes_doc = {
        "howTo": {
            "ko": "곡을 더하려면 scenes 배열에 객체를 추가하세요. durationSec는 재생 길이(초)입니다. performers[].points는 좌석도 픽셀(source.png와 같은 841×611, 무대가 위, y가 아래로 증가)입니다. keys의 t는 초, u는 그 점열 위의 위치(0이 시작, 1이 끝)입니다. 왕복이면 points 안에 돌아가는 점을 넣거나 u를 1까지 올렸다가 0으로 되돌리세요. confidence에 추정임을 적고, note에 근거를 남기세요. highlights는 비워 두었습니다. 좌석을 강조하고 싶으면 {color, seats:[\"A-1-1\"]}를 넣으면 지도에 표시됩니다. 오디오 파일은 넣지 마세요. 화면에서 자기 기기의 파일을 고릅니다.",
            "ja": "曲を足すには scenes にオブジェクトを追加します。durationSec は秒です。performers[].points は座席図のピクセル（source.png と同じ 841×611、ステージが上、y は下向き）です。keys の t は秒、u はその点列上の位置（0が開始、1が終端）です。往復は点列に戻りを入れるか、u を 1 まで上げて 0 に戻します。推定なら confidence と note に根拠を書いてください。highlights は空です。席を強調するなら {color, seats:[\"A-1-1\"]} を入れると図に出ます。音声ファイルは置かないでください。画面で自分の端末のファイルを選びます。",
        },
        "mappingNotes": mapping,
        "characters": [
            {"id": k, "name": {"ko": v["ko"], "ja": v["ja"]}, "color": v["color"], "group": v["group"]}
            for k, v in CHAR.items()
        ],
        "scenes": scenes,
    }

    venue = {
        "name": {"ko": "클럽 eX · 시나가와 프린스 호텔", "ja": "クラブeX・品川プリンスホテル"},
        "show": {"ko": "프리티 가디언 세일러 문 -Shining Theater Shinagawa Tokyo-", "ja": "美少女戦士セーラームーン -Shining Theater Shinagawa Tokyo-"},
        "sources": [
            {
                "what": "hall-spec",
                "url": "https://www.princehotels.co.jp/shinagawa/clubex/about.html",
                "note": "Area 415.265 m2, ceiling 7.9 m, capacity 450 including 2F balcony rooms (15 rooms, 108 seats). Standard circular stage inner diameter 4 m / outer 6 m, hanamichi 8.83 m × 2.0 m, lift 0–80 cm. Those stage figures are the venue's stock layout, not the STST set.",
            }
        ],
        "map": {"width": 841, "height": 611, "originPx": [422, 298], "pxPerMeter": 26.7},
        "hall": {
            "diameterM": 23.0,
            "areaM2": 415.265,
            "ceilingM": 7.9,
            "note": "Diameter treats the published floor area as a circle. The real room is a round hall, not a perfect disc.",
        },
        "stage": {
            "mainHeightM": 0.72,
            "thrustHeightM": 0.48,
            "stepHeightM": 0.2,
            "mainRectPx": [230, 70, 610, 230],
            "thrustRectPx": [348, 200, 494, 362],
            "stepRectPx": [330, 355, 512, 400],
            "thrustTipPx": [416, 362],
            "stageFrontPx": [420, 230],
            "note": "The blue circle on the route drawing is taken as the hall wall. Its pixel radius is about 307, and the published floor area (415.265 m2) is treated as a 23 m circle, which sets the scale at 26.7 px/m. On that scale the drawn thrust is about 5.5 m wide and 4.6 m long. The stock hanamichi (8.83 m × 2.0 m) is a different, narrower runway and was not used as this show's thrust. Deck height sits inside the venue's 0–80 cm lift range but was not measured on site.",
        },
        "seating": {
            "eyeHeightM": 1.15,
            "psPlatformM": 0.4,
            "headRadiusM": 0.14,
            "headCenterM": 1.22,
            "note": "1F P and S are on one flat floor (no rake). Only PS sofas sit on a raised platform. Platform height is an estimate, not a measured riser.",
        },
        "balcony": {
            "approximate": True,
            "rooms": 15,
            "seats": 108,
            "floorM": 3.35,
            "note": "2F is 15 balcony rooms, 108 seats, from the venue page. Positions and height are not from a 2F chart.",
        },
        "doors": [
            {"id": 1, "px": [150, 175], "label": {"ko": "1번 문 · 로비", "ja": "ドア1・ロビー"}, "approx": True},
            {"id": 2, "px": [95, 455], "label": {"ko": "2번 문", "ja": "ドア2"}, "approx": True},
            {"id": 3, "px": [755, 455], "label": {"ko": "3번 문", "ja": "ドア3"}, "approx": True},
        ],
        "numbering": {
            "ko": "칸 위치는 동선 그림의 밑바탕 좌석도에서 가져왔습니다. 줄은 무대에 가까운 쪽이 1열입니다. 각 줄의 1번은 중앙 통로에 가까운 끝입니다. 2026년 12월 공식 1층 좌석표 사진은 빛 반사로 글자 단위까지 읽히지 않아, 번호와 일부 P/S/PS 구분은 근사입니다. 작성자 포스트에는 새 배치도가 이전보다 약 20석 많아 보인다고 되어 있어, 이 칸 수와 공식 표가 다를 수 있습니다.",
            "ja": "マスの位置は動線図の下絵から取りました。列はステージに近い方が1列です。各列の1番は中央通路に近い端です。2026年12月の公式1階座席表は反射で文字まで読めず、番号と一部のP/S/PS区分は近似です。投稿には新しい配置図が以前より約20席多く見えるとあり、このマス数と公式表は違うことがあります。",
        },
    }

    (OUT / "seats.json").write_text(
        json.dumps({"seats": seats, "numbering": venue["numbering"]}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (OUT / "venue.json").write_text(json.dumps(venue, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "scenes.json").write_text(json.dumps(scenes_doc, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
