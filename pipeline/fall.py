"""Falling through cloud layers, drawn on the CPU with numpy and OpenCV.

python fall.py TIMING.json OUT_DIR --probe DIR --astronaut DIR [--frames 0,100] [--jobs 2]
Covers the shots clouds, storm, probe and deep; every action follows the word times in
TIMING.json. Existing frames are skipped.
"""
import argparse
import json
import math
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

GAP, VISIBLE, UV, TEX, LOOP = 0.50, 9.5, 0.085, 2048, 150
SHOTS = ("clouds", "storm", "probe", "deep")


def ease(x, lo, hi):
    x = min(1.0, max(0.0, (x - lo) / (hi - lo)))
    return x * x * (3 - 2 * x)


def smooth(x, lo, hi):
    x = np.clip((x - lo) / (hi - lo), 0, 1)
    return x * x * (3 - 2 * x)


def along(keys, t):
    """Smoothly interpolate [(time, value or tuple), ...]."""
    if t <= keys[0][0]:
        return np.array(keys[0][1], np.float32)
    for (t1, v1), (t2, v2) in zip(keys, keys[1:]):
        if t <= t2:
            k = ease(t, t1, t2)
            return np.array(v1, np.float32) * (1 - k) + np.array(v2, np.float32) * k
    return np.array(keys[-1][1], np.float32)


def field(rng, size, power, low):
    """Tileable noise with unit deviation."""
    f = np.hypot(np.fft.fftfreq(size)[:, None], np.fft.rfftfreq(size)[None, :]) * size
    f[0, 0] = 1
    spec = np.fft.rfft2(rng.standard_normal((size, size))) * f ** -power * (1 - np.exp(-(f / low) ** 2))
    x = np.fft.irfft2(spec, (size, size))
    return x / x.std(), f


def cloud_texture(seed, size=TEX):
    """Tileable map: channel 0 = light and shade, channel 1 = density."""
    rng = np.random.default_rng(seed)
    base, f = field(rng, size, 1.8, 4)
    wx, wy = field(rng, size, 2.6, 3)[0], field(rng, size, 2.6, 3)[0]
    iy, ix = np.indices((size, size))
    base = base[(iy + wy * size * .022).astype(int) % size, (ix + wx * size * .022).astype(int) % size]
    spec = np.fft.rfft2(base)
    shade = np.zeros_like(base)
    for cut, weight, step in ((14, .5, 24), (45, .32, 9), (160, .18, 3)):   # big billows to fine wisps
        soft = np.fft.irfft2(spec * np.exp(-(f / cut) ** 2), (size, size))
        slope = soft - np.roll(soft, (step, step), (0, 1))
        shade += weight * slope / slope.std()
    out = np.zeros((size, size, 2), np.float32)
    out[..., 0], out[..., 1] = smooth(shade, -1.9, 2.1), smooth(base, -.05, 1.35)
    return out


def bolt_points(rng, a, b, rough=.22):
    pts = [np.array(a, float), np.array(b, float)]
    for _ in range(6):
        nxt = [pts[0]]
        for p, q in zip(pts, pts[1:]):
            d = q - p
            nxt += [(p + q) / 2 + np.array([-d[1], d[0]]) * rng.normal(0, rough), q]
        pts = nxt
    return pts


class Scene:
    def __init__(self, timing, probe_dir, astro_dir, width):
        self.fps = timing["fps"]
        shots = {s["shot"]: s for s in timing["shots"]}
        t0 = shots["clouds"]["start"]
        S = self.S = {k: shots[k]["start"] - t0 for k in SHOTS}
        C = self.C = {k: v - t0 for k, v in timing["cues"].items()}
        self.flashes = [x - t0 for x in timing["flashes"]]
        self.total = sum(shots[k]["frames"] for k in SHOTS)
        end = self.total / self.fps
        self.probe_dir, self.astro_dir = Path(probe_dir), Path(astro_dir)
        self.w, self.h = width, width * 16 // 9
        self.tex = [cloud_texture(21 + i) for i in range(3)]

        # Fall speed and sideways wind, summed up into positions for every frame.
        speed = [(0, 11.0), (1.0, 7.5), (C["keep"] - 1.2, 3.0), (S["storm"], 3.2), (S["probe"], 2.3),
                 (S["deep"], 2.3), (S["deep"] + 1.0, 4.2), (end, 4.6)]
        wind = [(S["storm"] - .5, 0.0), (S["storm"] + .5, 4.2), (C["dark"], 3.6), (S["probe"] + .4, 0.0)]
        times = np.arange(self.total + 1) / self.fps
        self.v = np.array([along(speed, t) for t in times]).ravel()
        self.gust = np.array([along(wind, t) for t in times]).ravel()
        self.z = -np.concatenate([[0], np.cumsum(self.v)]) / self.fps
        self.wx = np.concatenate([[0], np.cumsum(self.gust)]) / self.fps

        rng = np.random.default_rng(5)
        deepest = -self.z[-1] + VISIBLE
        n = int(deepest / GAP) + 3
        self.off = rng.uniform(0, 1, (n, 2)).tolist()
        self.ang = rng.uniform(0, 2 * math.pi, n)
        m = int(26 * deepest)
        self.ice = np.stack([rng.uniform(-4.5, 4.5, m), rng.uniform(-4.5, 4.5, m), -rng.uniform(0, deepest, m)], 1)
        self.vapor = np.stack([rng.uniform(0, 2 * math.pi, 420), rng.uniform(0, 1, 420) ** .5,
                               rng.uniform(0, .75, 420), rng.uniform(.4, 1.6, 420), rng.normal(0, 1, 420)], 1)
        self.erode = cv2.resize(field(rng, 256, 1.6, 4)[0].astype(np.float32), (512, 512)) * .22 + .5

        def keys(i):
            return [(k[0], k[i]) for k in look]
        # (seconds, lit, shadow, depths, cloud cover), linear light
        look = [
            (0.0, (1.05, .90, .68), (.42, .22, .11), (.40, .20, .09), .92),
            (S["storm"] - .5, (.95, .72, .48), (.30, .14, .065), (.25, .11, .05), .92),
            (S["storm"] + .8, (.62, .38, .24), (.10, .04, .022), (.07, .030, .018), .92),
            (C["dark"] - .05, (.50, .30, .19), (.07, .028, .018), (.045, .020, .014), .9),
            (C["dark"] + .75, (.055, .055, .075), (.006, .006, .010), (.004, .004, .008), .8),
            (S["probe"] + .5, (.14, .15, .20), (.014, .014, .022), (.010, .011, .020), .72),
            (S["deep"] - .1, (.13, .12, .15), (.014, .012, .018), (.012, .010, .014), .70),
            (C["crush"], (.12, .055, .045), (.012, .005, .005), (.10, .020, .008), .82),
            (C["heat"] + .3, (.17, .040, .013), (.009, .002, .002), (.70, .13, .018), .85),
            (end, (.42, .10, .02), (.02, .004, .002), (1.9, .52, .08), .80),
        ]
        self.look = [keys(i) for i in range(1, 5)]

    def flash(self, t):
        level, which = 0.0, None
        for i, s in enumerate(self.flashes):
            for off, power in ((0, .5), (.12, 1.0), (.33, .5)):
                if s + off <= t < s + 1.2:
                    level += power * math.exp(-(t - s - off) * 9)
                    which = i
        return level, which

    def frame(self, f):
        t, S, C, w, h = f / self.fps, self.S, self.C, self.w, self.h
        lit, dark, deep = (along(k, t) for k in self.look[:3])
        cover = float(along(self.look[3], t))
        level, which = self.flash(t)
        blue = np.array((.55, .68, 1.0), np.float32)
        lit, dark, deep = lit + blue * .75 * level, dark + blue * .05 * level, deep + blue * .16 * level

        # Camera: looking mostly down with slow, smooth sway. Only the crushing gives a short jolt.
        g = float(self.gust[f]) / 4
        jolt = math.exp(-6 * (t - C["crush"])) if t >= C["crush"] else 0
        jx = .010 * g * math.sin(5.1 * t) + .012 * jolt * math.sin(47 * t)
        jy = .014 * g * math.sin(4.3 * t + 1) + .010 * jolt * math.sin(41 * t)
        tilt, roll = math.radians(25 + 3 * math.sin(.5 * t)) + jx, math.radians(6 * t) + jy
        ct, st, cr, sr = math.cos(tilt), math.sin(tilt), math.cos(roll), math.sin(roll)
        R = np.array([[cr, -sr * ct, sr * st], [sr, cr * ct, -cr * st], [0, st, ct]])
        z, focal = float(self.z[f]), h / 2 / math.tan(math.radians(36))
        side = R[:, 0]                                  # wind blows across the picture
        sx, sy = float(side[0]), float(side[1])
        x = ((np.arange(w) - w / 2 + .5) / focal).astype(np.float32)[None, :]
        y = (-(np.arange(h) - h / 2 + .5) / focal).astype(np.float32)[:, None]
        dx, dy, dz = (r0 * x + r1 * y - r2 for r0, r1, r2 in R.tolist())   # plain floats keep float32
        slant = np.sqrt(dx * dx + dy * dy + dz * dz) / -dz
        ax, ay = dx / -dz, dy / -dz
        coarse = cv2.resize(slant, (w // 12, h // 12), interpolation=cv2.INTER_AREA)
        tint = np.stack([deep, dark, lit - dark], 1).astype(np.float32)

        img = np.empty((h, w, 3), np.float32)
        img[:] = deep
        if which is not None and level > .12:
            self.draw_bolt(img, which, level)

        actors = [a for a in (self.astronaut(f, t, lit, level), self.probe(f, t)) if a]
        actors.sort(key=lambda a: -a["depth"])
        blow = float(self.wx[f])
        window = np.ones_like(coarse)                    # thins the cloud in front of drawn actors
        first = max(0, int(math.ceil((-z + .12) / GAP)))
        for k in range(min(len(self.off) - 1, int((-z + VISIBLE) / GAP)), first - 1, -1):
            d = k * GAP + z                              # far to near, actors slotted in by depth
            while actors and actors[0]["depth"] > d:
                actor = actors.pop(0)
                self.draw_actor(img, actor, t)
                gx = (np.arange(w // 12, dtype=np.float32)[None, :] * 12 + 6 - actor["cx"]) / (actor["size"] * .40)
                gy = (np.arange(h // 12, dtype=np.float32)[:, None] * 12 + 6 - actor["cy"]) / (actor["size"] * .40)
                window = window * (1 - .78 * np.exp(-(gx * gx + gy * gy)))
            ca, sa = math.cos(self.ang[k]) * UV, math.sin(self.ang[k]) * UV
            px, py = ax * d - blow * sx, ay * d - blow * sy
            u = (px * ca - py * sa + self.off[k][0]) * TEX
            v = (px * sa + py * ca + self.off[k][1]) * TEX
            s = cv2.remap(self.tex[k % 3], u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
            shade, dens = cv2.split(s)
            # Fades and haze vary slowly, so work them out small and enlarge them.
            dist = coarse * d
            fade = smooth(dist, .35, 2.0) * (1 - smooth(dist, 8, 16)) * (.8 * cover * (1 - ease(d, 6.5, VISIBLE))) * window
            clear = np.exp(-np.maximum(dist - .8, 0) * .26)
            fade, clear = (cv2.resize(m, (w, h), interpolation=cv2.INTER_LINEAR) for m in (fade, clear))
            alpha = cv2.multiply(dens, fade)
            near = cv2.multiply(alpha, clear)
            weights = cv2.merge([cv2.subtract(alpha, near), near, cv2.multiply(near, shade)])
            keep = 1 - alpha
            img = cv2.add(cv2.multiply(img, cv2.merge([keep, keep, keep])), cv2.transform(weights, tint))
        for a in actors:
            self.draw_actor(img, a, t)
        self.draw_ice(img, R, f, z, blow, side, focal, lit)
        return self.finish(img, f)

    # ---------- things in the scene ----------
    def draw_ice(self, img, R, f, z, blow, side, focal, lit):
        """Ice crystals, drawn as the streak they leave while the shutter is open."""
        layer = np.zeros(img.shape[:2], np.float32)
        near = self.ice[(self.ice[:, 2] < z - .3) & (self.ice[:, 2] > z - 7)].copy()
        near[:, :2] = (near[:, :2] + blow * side[:2] + 4.5) % 9 - 4.5
        near = near[np.hypot(near[:, 0], near[:, 1]) > .35]
        ends = []
        for s in (0, .022):
            c = (near - (0, 0, z) + s * (self.gust[f] * side + np.array([0, 0, self.v[f]]))) @ R
            front = np.maximum(-c[:, 2], .05)
            ends.append((self.w / 2 + focal * c[:, 0] / front, self.h / 2 - focal * c[:, 1] / front, front))
        for x1, y1, d1, x2, y2 in zip(*ends[0], *ends[1][:2]):
            if -50 < x1 < self.w + 50 and -50 < y1 < self.h + 50 and abs(x2) < 4000 and abs(y2) < 4000:
                cv2.line(layer, (int(x1 * 16), int(y1 * 16)), (int(x2 * 16), int(y2 * 16)),
                         float(min(1, 1.4 / d1)), 1 if d1 > 1.6 else 2, cv2.LINE_AA, 4)
        img += layer[..., None] * lit * .5

    def draw_bolt(self, img, which, level):
        rng = np.random.default_rng(100 + which)
        layer = np.zeros(img.shape[:2], np.float32)
        a = np.array([rng.uniform(.15, .85) * self.w, rng.uniform(.05, .2) * self.h])
        b = np.array([rng.uniform(.2, .8) * self.w, rng.uniform(.6, .85) * self.h])
        main = bolt_points(rng, a, b)
        strands = [(main, 4)]
        for _ in range(4):
            i = rng.integers(8, len(main) - 12)
            strands.append((bolt_points(rng, main[i], main[i] + rng.normal(0, .16, 2) * self.h), 2))
        for pts, thick in strands:
            cv2.polylines(layer, [np.int32(np.array(pts) * 16)], False, 1.0, thick, cv2.LINE_AA, 4)
        glow = cv2.GaussianBlur(layer, (0, 0), self.w / 28) * 9 + cv2.GaussianBlur(layer, (0, 0), self.w / 120) * 2
        img += ((layer * 9 + glow) * min(1.2, level))[..., None] * np.array((.62, .74, 1), np.float32)

    def astronaut(self, f, t, lit, level):
        """That's you: drops in past the camera, is blown about, then swallowed by the dark."""
        S, C = self.S, self.C
        gone = ease(t, C["dark"] + .1, C["dark"] + 1.3)
        if t < .15 or gone >= 1:
            return None
        enter, g = 1 - ease(t, .15, 1.9), float(self.gust[f]) / 4
        depth = 2.6 - 1.9 * enter + 4.5 * gone
        return dict(kind="astro", depth=depth, size=self.w * .80 * 2.6 / depth,
                    cx=self.w * (.5 + .05 * math.sin(.9 * t) + g * (.15 * math.sin(1.9 * t + .5)) + .10 * enter),
                    cy=self.h * (.37 + .025 * math.sin(1.2 * t) - .42 * enter),
                    angle=14 * math.sin(.7 * t) + g * 26 * math.sin(1.6 * t) + 30 * enter,
                    path=self.astro_dir / f"a_{f % LOOP:04d}.png", fade=1 - ease(gone, .55, 1),
                    light=np.minimum(lit * 1.05 + .02, 1.25).astype(np.float32))

    def probe(self, f, t):
        S, C = self.S, self.C
        t0 = C["drop"] - .15
        if t < t0 or t > C["vapor"] + .95:
            return None
        enter = 1 - ease(t, t0, t0 + 1.2)
        depth = 2.4 - 1.7 * enter + 1.0 * ease(t, S["deep"], C["heat"])
        return dict(kind="probe", depth=depth, size=self.w * .66 * 2.4 / depth, angle=0.0, fade=1.0,
                    cx=self.w * (.5 + .05 * math.sin(.9 * t) + .06 * enter),
                    cy=self.h * (.40 + .015 * math.sin(1.3 * t) - .45 * enter),
                    path=self.probe_dir / f"p_{f - round(S['probe'] * self.fps):04d}.png",
                    light=np.ones(3, np.float32))

    def draw_actor(self, img, a, t):
        sprite = cv2.imread(str(a["path"]), cv2.IMREAD_UNCHANGED)
        if sprite is None:
            raise FileNotFoundError(a["path"])
        n, size, C = sprite.shape[0], a["size"], self.C
        sprite = sprite.astype(np.float32) / 255
        sprite[..., :3] = sprite[..., 2::-1] ** 2.2 * sprite[..., 3:]
        burn = ease(t, C["heat"] - .15, C["heat"] + .5) if a["kind"] == "probe" else 0
        melt = ease(t, C["vapor"] - .05, C["vapor"] + .75) if a["kind"] == "probe" else 0
        if melt > 0:                                    # eaten away in patches with bright edges
            noise, front = cv2.resize(self.erode, (n, n)), melt * 1.5 - .2
            left = smooth(noise, front - .04, front + .04)
            rim = np.exp(-((noise - front) / .06) ** 2) * sprite[..., 3]
            sprite *= left[..., None]
            sprite[..., :3] += rim[..., None] * np.array((1.6, .9, .3), np.float32)
        M = cv2.getRotationMatrix2D((n / 2, n / 2), a["angle"], size / n)
        M[:, 2] += (a["cx"] - n / 2, a["cy"] - n / 2)
        if size < n * .8:                               # avoid shimmer when shrinking
            sprite = cv2.GaussianBlur(sprite, (0, 0), .45 * n / size)
        s = cv2.warpAffine(sprite, M, (self.w, self.h), flags=cv2.INTER_LINEAR) * a["fade"]
        halo = cv2.GaussianBlur(s[..., 3], (0, 0), size / 11)   # shadow around it, so it stands out
        img *= 1 - (.50 + .22 * burn) * halo[..., None]
        img *= 1 - np.clip(s[..., 3:], 0, 1)
        img += s[..., :3] * a["light"] * (1 + burn * np.array((2.6, 1.5, -.40), np.float32))   # molten orange
        if burn > 0:
            glow = cv2.GaussianBlur(s[..., 3], (0, 0), size / 7)
            img += glow[..., None] * np.array((.50, .12, .012), np.float32) * burn
        if melt > 0:
            self.draw_vapor(img, a, t - C["vapor"])

    def draw_vapor(self, img, a, age):
        """Glowing droplets stream off the melting metal and trail upwards."""
        layer = np.zeros(img.shape[:2], np.float32)
        for th, r, born, v, wob in self.vapor:
            life = age - born * .75
            if life <= 0:
                continue
            x = a["cx"] + a["size"] * (.30 * r * math.cos(th) * (1 + v * life) + .05 * wob * life)
            y = a["cy"] + a["size"] * (.20 * r * math.sin(th) * (1 + v * life) - .55 * v * life)
            cv2.circle(layer, (int(x * 16), int(y * 16)), int(16 * a["size"] * .006 * (1 + v)),
                       float(math.exp(-2.6 * life)), -1, cv2.LINE_AA, 4)
        layer = cv2.GaussianBlur(layer, (0, 0), 1.2) + 1.5 * cv2.GaussianBlur(layer, (0, 0), 9)
        img += layer[..., None] * np.array((2.4, 1.1, .25), np.float32)

    def finish(self, img, f):
        small = cv2.resize(np.maximum(img - .75, 0), None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA)
        img = img + cv2.resize(cv2.GaussianBlur(small, (0, 0), self.w / 70), (self.w, self.h)) * .55
        yy, xx = np.ogrid[-1:1:self.h * 1j, -1:1:self.w * 1j]
        img *= (1 - .30 * np.clip(xx * xx * .6 + yy * yy * .7, 0, 1.3))[..., None].astype(np.float32)
        img = img * (2.51 * img + .03) / (img * (2.43 * img + .59) + .14)      # filmic curve
        img = np.clip(img, 0, 1) ** (1 / 2.2)
        img += np.random.default_rng(f).normal(0, .007, img.shape[:2]).astype(np.float32)[..., None]
        return (np.clip(img, 0, 1) * 255 + .5).astype(np.uint8)[..., ::-1]


_scene = None


def setup(*args):
    global _scene
    cv2.setNumThreads(1)
    _scene = Scene(*args)


def work(job):
    f, path = job
    t0 = time.time()
    ok, buf = cv2.imencode(".png", _scene.frame(f), [cv2.IMWRITE_PNG_COMPRESSION, 2])
    tmp = Path(path).with_suffix(".tmp")
    tmp.write_bytes(buf.tobytes())
    tmp.replace(path)
    return time.time() - t0


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("timing")
    p.add_argument("out")
    p.add_argument("--probe", required=True)
    p.add_argument("--astronaut", required=True)
    p.add_argument("--frames", default="")
    p.add_argument("--width", type=int, default=720)
    p.add_argument("--jobs", type=int, default=2)
    a = p.parse_args()
    timing = json.loads(Path(a.timing).read_text())
    total = sum(s["frames"] for s in timing["shots"] if s["shot"] in SHOTS)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    frames = [int(x) for x in a.frames.split(",")] if a.frames else range(total)
    jobs = [(f, str(out / f"f_{f:04d}.png")) for f in frames]
    if not a.frames:
        jobs = [j for j in jobs if not Path(j[1]).exists()]
    start = time.time()
    with ProcessPoolExecutor(a.jobs, initializer=setup,
                             initargs=(timing, a.probe, a.astronaut, a.width)) as ex:
        times = list(ex.map(work, jobs))
    if times:
        print(f"{len(times)} frames in {time.time() - start:.0f}s, {np.mean(times):.1f}s each per worker")
