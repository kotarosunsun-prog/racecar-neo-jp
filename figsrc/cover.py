"""Book cover (1000 x 1400, shown by Zenn at 500 x 700): a car driving a wide course with obstacles, seen from above,
plotting what its LIDAR sees.
- the course: straights joined by rounded 90-degree corners (not drawn: it shows only where the LIDAR has hit it)
- the obstacles: boxes in the lane; the path driven so far swings around the ones behind, the planned path around the next
- the LIDAR: points from the sim2d model (720 points per turn); the current scan is bright, with rays and a sweep
  (an obstacle casts a shadow in it), and the scans taken along the way stay on as a faint map of the walls behind
Usage: python3 cover.py [variant]   variant: cyan (default) / orange / green
Writes ../books/racecar-neo-jp/cover.png (or cover_<variant>.png in the folder given by COVER_OUT, if set)."""
import math, os, sys
import numpy as np
import matplotlib
import matplotlib.patches
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.collections import LineCollection
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sim2d

VARIANTS = {
    "cyan":   dict(bg="#0B1020", near="#FF4FD8", far="#38E1FF", accent="#38E1FF", car="#F1F3F5", stripe="#FF6B6B", path="#FFD43B"),
    "orange": dict(bg="#120C08", near="#FFE066", far="#FF6B2C", accent="#FF922B", car="#F1F3F5", stripe="#339AF0", path="#E9ECEF"),
    "green":  dict(bg="#07130F", near="#D8F5A2", far="#20C997", accent="#38D9A9", car="#F1F3F5", stripe="#FF6B6B", path="#FFD43B"),
}
W, H = 1000, 1400
XL, YL = (-212, 223), (-180, 429)          # visible world (cm): 2.3 px per cm
FONT_BLACK = "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"
FONT_BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FONT_REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
FONT_MONO = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"   # index 5: Noto Sans Mono CJK JP
HALF = 68                                   # half the width of the track (cm)

# centre line of the course (cm), from the bottom edge to the top edge
CTRL = [(148, -360), (148, -140), (-136, -140), (-136, 90), (148, 90), (148, 340), (-110, 340), (-110, 580)]
OBSTACLES = [(-420, 30), (-230, -32), (115, 24), (330, -30), (520, 28)]   # (cm along the course from the car, cm to the left)
BOX = 26                                    # size of an obstacle (cm)
CORNER = 95                                 # radius of the corners (cm)
CAR_AT = (-10, 90)                        # the car is at the point of the course nearest to this


def catmull(points, n=40):
    p = np.array(points, float)
    p = np.vstack([p[0], p, p[-1]])
    out = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        for t in np.linspace(0, 1, n, endpoint=False):
            t2, t3 = t * t, t * t * t
            out.append(0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(p[-2])
    return np.array(out)


def fillet(points, r=CORNER, n=24):
    """a polyline whose corners are rounded with radius r"""
    p = np.array(points, float)
    out = [p[0]]
    for a, b, c in zip(p[:-2], p[1:-1], p[2:]):
        u, w = (a - b) / np.linalg.norm(a - b), (c - b) / np.linalg.norm(c - b)
        half = math.acos(np.clip(u @ w, -1, 1)) / 2
        d = r / math.tan(half)
        p1, p2 = b + u * d, b + w * d
        bis = (u + w) / np.linalg.norm(u + w)
        centre = b + bis * r / math.sin(half)
        a1, a2 = math.atan2(*(p1 - centre)[::-1]), math.atan2(*(p2 - centre)[::-1])
        da = (a2 - a1 + math.pi) % (2 * math.pi) - math.pi
        out += [centre + r * np.array([math.cos(a1 + da * k / n), math.sin(a1 + da * k / n)]) for k in range(n + 1)]
    out.append(p[-1])
    return np.array(out)


def resample(line, step=4.0):
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(line, axis=0).T))]
    s = np.arange(0, d[-1], step)
    return np.c_[np.interp(s, d, line[:, 0]), np.interp(s, d, line[:, 1])], s


def normals(line):
    t = np.gradient(line, axis=0)
    t /= np.hypot(t[:, 0], t[:, 1])[:, None]
    return np.c_[-t[:, 1], t[:, 0]], t


def track():
    centre, s = resample(fillet(CTRL))
    n, t = normals(centre)
    left, right = centre + HALF * n, centre - HALF * n
    segs = []
    for wall in (left, right):
        w = wall[::3]
        segs += [(a[0], a[1], b[0], b[1]) for a, b in zip(w[:-1], w[1:])]
    # obstacles (boxes) in the lane, placed by distance along the course from the car, and to one side
    k_car = int(np.argmin(np.hypot(*(centre - np.array(CAR_AT)).T)))
    obstacles = []
    for ds, lat in OBSTACLES:
        k = int(np.argmin(np.abs(s - (s[k_car] + ds))))
        c = centre[k] + lat * n[k]
        corners = [c + BOX / 2 * (a_ * t[k] + b_ * n[k]) for a_, b_ in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        segs += [(p[0], p[1], q[0], q[1]) for p, q in zip(corners, corners[1:] + corners[:1])]
        obstacles.append((s[k], lat, np.array(corners)))
    return centre, s, n, t, left, right, segs, obstacles, k_car


def scene(v, path):
    centre, s, n, t, left, right, segs, obstacles, k_car = track()
    # the path: it swings to the other side of each obstacle, and back to the middle afterwards
    off = np.zeros_like(s)
    for so, lat, _ in obstacles:
        off += -np.sign(lat) * 34 * np.exp(-((s - so) / 75) ** 2)
    driven = centre + off[:, None] * n
    car_xy = driven[k_car]
    d_dir = np.gradient(driven, axis=0)[k_car]
    psi = math.atan2(d_dir[1], d_dir[0])
    # how much the course bends just ahead of the car decides how far the front wheels turn
    ahead = np.gradient(driven, axis=0)[min(k_car + 10, len(t) - 1)]
    steer = math.atan2(d_dir[0] * ahead[1] - d_dir[1] * ahead[0], d_dir @ ahead)
    steer = float(np.clip(steer * 2.0, -0.4, 0.4))   # > 0: turning left (counterclockwise)

    cmap = LinearSegmentedColormap.from_list("d", [v["near"], v["far"]])
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_facecolor(v["bg"]); fig.patch.set_facecolor(v["bg"])
    ax.set_xlim(*XL); ax.set_ylim(*YL); ax.set_aspect("equal"); ax.axis("off")

    # a faint grid (the "map" the car is filling in) and range rings around the car
    for gx in np.arange(-250, 251, 50):
        ax.plot([gx, gx], YL, color=v["accent"], lw=0.5, alpha=0.06, zorder=0)
    for gy in np.arange(-200, 476, 50):
        ax.plot(XL, [gy, gy], color=v["accent"], lw=0.5, alpha=0.06, zorder=0)
    for r in (100, 200, 300):
        ax.add_patch(plt.Circle(car_xy, r, fill=False, edgecolor=v["accent"], lw=1.0, alpha=0.16, zorder=0))
    # the LIDAR's sweep: a fan behind the beam, fading out, reaching only as far as the beam hits
    wc = sim2d.World(segs, x=car_xy[0], y=car_xy[1], heading_deg=math.degrees(psi), seed=99, max_range=1000)
    dc = wc._raw_scan()
    dc = np.where((dc > 0) & (dc < 520), dc, 520)
    wa = wc.psi - wc.phi                      # world angle of each LIDAR point
    beam = 0.05                               # world angle of the beam right now (rad); it turns clockwise
    rel = (wa - beam) % (2 * math.pi)           # how far each point is behind the beam (rad)
    for m in range(14):                         # stacked fans: brightest just behind the beam
        span = 1.1 * (m + 1) / 14
        idx = np.where(rel <= span)[0]
        idx = idx[np.argsort(rel[idx])]
        poly = [car_xy] + [car_xy + dc[i] * np.array([math.cos(wa[i]), math.sin(wa[i])]) for i in idx]
        ax.add_patch(plt.Polygon(poly, facecolor=v["accent"], edgecolor="none", alpha=0.035, zorder=1))
    ib = int(np.argmin(np.abs((wa - beam + math.pi) % (2 * math.pi) - math.pi)))
    tip = car_xy + dc[ib] * np.array([math.cos(wa[ib]), math.sin(wa[ib])])
    ax.plot([car_xy[0], tip[0]], [car_xy[1], tip[1]], color=v["accent"], lw=1.4, alpha=0.6, zorder=1)
    ax.add_patch(plt.Circle(tip, 5, facecolor=v["accent"], alpha=0.9, zorder=3))
    # the obstacles: dark boxes with a faint outline (the LIDAR points on their faces light them up)
    for _, _, corners in obstacles:
        ax.add_patch(plt.Polygon(corners, facecolor="#1A2030", edgecolor=v["near"], lw=1.4, alpha=0.9, zorder=2.5))
    # LIDAR: earlier scans along the driven path (faint), then the current scan (bright, with rays and glow)
    poses = list(range(0, k_car, 6)) + [k_car]
    for j, k in enumerate(poses):
        cur = k == k_car
        dk = np.gradient(driven, axis=0)[k]
        w = sim2d.World(segs, x=driven[k, 0], y=driven[k, 1], heading_deg=math.degrees(math.atan2(dk[1], dk[0])),
                        seed=j, lidar_rel_noise=0.01, max_range=1000)
        d = w._raw_scan()
        ok = (d > 0) & (d < (520 if cur else 260))
        ang = w.psi - w.phi
        px, py = w.x + d[ok] * np.cos(ang[ok]), w.y + d[ok] * np.sin(ang[ok])
        c = cmap(np.clip(d[ok] / 260, 0, 1))
        if cur:
            for i in np.where(ok)[0][::5]:
                ax.plot([w.x, w.x + d[i] * math.cos(ang[i])], [w.y, w.y + d[i] * math.sin(ang[i])],
                        color=v["accent"], lw=0.6, alpha=0.15, zorder=1)
            for sz, a in ((120, 0.05), (45, 0.15)):
                ax.scatter(px, py, s=sz, c=c, alpha=a, linewidths=0, zorder=2)
            ax.scatter(px, py, s=13, c=c, alpha=1.0, linewidths=0, zorder=3)
        else:
            ax.scatter(px, py, s=3.5, c=c, alpha=0.06 + 0.14 * j / len(poses), linewidths=0, zorder=2)

    # the path driven so far (fading in towards the car), and the path planned ahead (dashed)
    past = driven[max(k_car - 160, 0):k_car + 1]
    segs_p = np.stack([past[:-1], past[1:]], axis=1)
    alpha = 0.12 + 0.83 * np.linspace(0.0, 1.0, len(segs_p)) ** 0.8
    col = np.array([matplotlib.colors.to_rgba(v["path"], a) for a in alpha])
    ax.add_collection(LineCollection(segs_p, colors=col, linewidths=3.0, zorder=4, capstyle="round"))
    plan = driven[k_car:k_car + 95]
    ax.plot(plan[:, 0], plan[:, 1], color=v["path"], lw=2.8, alpha=0.9, ls=(0, (2.5, 3.5)), zorder=4,
            solid_capstyle="round")
    tip, prev = plan[-1], plan[-6]
    ax.annotate("", xy=tip, xytext=prev, arrowprops=dict(arrowstyle="-|>", color=v["path"], alpha=0.8, lw=0), zorder=4)

    # the car, seen from above, heading psi, front wheels turned by steer (car frame: x right, y forward, cm)
    SC = 1.3                                   # draw the car a little larger than life, so it reads on a small cover

    def to_world(pts):
        pts = np.asarray(pts, float) * SC
        c_, s_ = math.cos(psi - math.pi / 2), math.sin(psi - math.pi / 2)
        return np.c_[pts[:, 0] * c_ - pts[:, 1] * s_ + car_xy[0], pts[:, 0] * s_ + pts[:, 1] * c_ + car_xy[1]]

    def rrect(cx, cy, w, h, r, turn=0.0, n=6):
        """a rounded rectangle centred at (cx, cy), turned by `turn` (rad), as a polygon in the car frame"""
        pts = []
        for qx, qy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180),
                           (w / 2 - r, -h / 2 + r, 270)):
            for k in range(n + 1):
                a = math.radians(a0 + 90 * k / n)
                pts.append((qx + r * math.cos(a), qy + r * math.sin(a)))
        pts = np.array(pts)
        cs, sn = math.cos(turn), math.sin(turn)
        return np.c_[pts[:, 0] * cs - pts[:, 1] * sn + cx, pts[:, 0] * sn + pts[:, 1] * cs + cy]

    def part(poly, color, z, alpha=1.0, edge=None, lw=0):
        ax.add_patch(plt.Polygon(to_world(poly), facecolor=color, edgecolor=edge or "none", lw=lw, alpha=alpha, zorder=z))

    # a soft glow under the car
    for r_, a_ in ((46, 0.05), (34, 0.07)):
        ax.add_patch(plt.Circle(to_world([(0, 2)])[0], r_ * SC, facecolor=v["accent"], alpha=a_, lw=0, zorder=4.5))
    # tyres (front ones turned), with a lighter tread line
    for cx, cy, turn in ((-15.5, -15, 0), (15.5, -15, 0), (-15.5, 15, steer), (15.5, 15, steer)):
        part(rrect(cx, cy, 8, 15, 2.5, turn), "#25292F", 5, edge="#ADB5BD", lw=1.2)
        part(rrect(cx, cy, 2.2, 11, 1.0, turn), "#343A40", 5.1)
    # chassis plate, front bumper and rear bumper
    part(rrect(0, 1, 23, 52, 5), "#2B3036", 5.5, edge="#495057", lw=1.0)
    part(rrect(0, 27.5, 21, 4, 2), "#212529", 5.6, edge=v["accent"], lw=1.0)
    part(rrect(0, -25.5, 18, 3.5, 1.7), "#212529", 5.6)
    # the body shell on top, narrowing towards the nose
    shell = np.array([(-10, -19), (10, -19), (11, 4), (9, 17), (5, 23), (-5, 23), (-9, 17), (-11, 4)])
    part(shell, v["car"], 6, edge="#0B1020", lw=1.5)
    part(np.array([(-2.6, -19), (2.6, -19), (2.6, 23), (-2.6, 23)]), v["stripe"], 6.05)                  # racing stripe
    part(np.array([(-6.5, 6), (6.5, 6), (5, 15), (3, 19), (-3, 19), (-5, 15)]), "#0B1020", 6.1, alpha=0.55)   # windscreen
    part(rrect(0, -11, 15, 9, 1.5), "#212529", 6.2)                                                   # computer
    for k in range(4):
        part(rrect(-4.5 + 3 * k, -11, 1.2, 6, 0.5), v["accent"], 6.3, alpha=0.55)
    # camera at the front, LIDAR on top
    part(rrect(0, 21, 9, 3.5, 1.2), "#212529", 6.4)
    ax.add_patch(plt.Circle(to_world([(0, 21.3)])[0], 1.2 * SC, facecolor=v["accent"], zorder=6.5))
    lid = to_world([(0, 3)])[0]
    ax.add_patch(plt.Circle(lid, 7.5 * SC, facecolor="#16191D", edgecolor="#495057", lw=1.2, zorder=7))
    ax.add_patch(plt.Circle(lid, 4.8 * SC, facecolor="none", edgecolor=v["accent"], lw=1.4, alpha=0.8, zorder=7.5))
    ax.add_patch(plt.Circle(lid, 2.2 * SC, facecolor=v["accent"], zorder=8))
    fig.savefig(path, facecolor=v["bg"]); plt.close(fig)
    to_px = lambda p: ((p[0] - XL[0]) / (XL[1] - XL[0]) * W, (YL[1] - p[1]) / (YL[1] - YL[0]) * H)
    return to_px(car_xy), steer


def text(img, v, car_px, steer):
    """dark bands at the top and bottom, the title, and small lines at the bottom"""
    band = Image.new("L", (W, H), 0)
    dband = ImageDraw.Draw(band)
    for y in range(H):
        a = 0
        if y < 600: a = 215 if y < 380 else int(215 * (600 - y) / 220)
        if y > 1230: a = int(205 * min(1, (y - 1230) / 80))
        dband.line([(0, y), (W, y)], fill=a)
    dark = Image.new("RGB", (W, H), v["bg"])
    img = Image.composite(dark, img, band)
    d = ImageDraw.Draw(img)

    f_small = ImageFont.truetype(FONT_BOLD, 34, index=0)
    f_title = ImageFont.truetype(FONT_BLACK, 104, index=0)
    f_sub = ImageFont.truetype(FONT_BOLD, 40, index=0)
    f_foot = ImageFont.truetype(FONT_REG, 30, index=0)
    x = 70
    f_sub = ImageFont.truetype(FONT_BOLD, 36, index=0)
    d.text((x, 92), "ミニカーで学ぶ", font=f_small, fill=v["accent"])
    d.text((x, 150), "自動運転", font=f_title, fill="#F8F9FA")
    d.text((x, 272), "制御入門", font=f_title, fill="#F8F9FA")
    d.rectangle([x, 418, x + 90, 424], fill=v["accent"])
    d.text((x, 446), "はじめてのプログラムから、", font=f_sub, fill="#DEE2E6")
    head = "自分で走る車まで、"
    d.text((x, 494), head, font=f_sub, fill="#DEE2E6")
    d.text((x + d.textlength(head, font=f_sub), 494), "この一冊で。", font=f_sub, fill=v["accent"])
    # no MIT or BWSI name on the cover (MIT's use-of-name policy): only what the book is based on
    d.text((x, 1296), "RACECAR Neo をもとにした、個人制作の解説書", font=f_foot, fill="#ADB5BD")
    d.text((x, 1338), "中学生・高校生のための Python と自動運転", font=f_foot, fill="#ADB5BD")
    return img


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "cyan"
    v = VARIANTS[name]
    out = os.environ.get("COVER_OUT")
    tmp = os.path.join(out or HERE, f"_scene_{name}.png")
    car_px, steer = scene(v, tmp)
    img = text(Image.open(tmp).convert("RGB").resize((W, H)), v, car_px, steer)
    os.remove(tmp)
    img.save(os.path.join(out, f"cover_{name}.png") if out else os.path.join(HERE, "..", "books", "racecar-neo-jp", "cover.png"))
