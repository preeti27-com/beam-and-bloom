"""Pre-renders every food animation used by Beam & Bloom.

You do NOT need this to run the app - the finished frames are already in /assets.
Re-run it only if you want to change how the food looks:

    pip install moderngl numpy pillow
    python tools/render_assets.py              # everything
    python tools/render_assets.py coffee cafe  # only some jobs
"""
import sys
import time
from pathlib import Path

import moderngl
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
SHADER = (Path(__file__).parent / "scene_shader.glsl").read_text(encoding="utf-8")
FPS = 24


class Studio:
    """Tiny progressive path tracer: averages many noisy samples per frame."""

    def __init__(self):
        self.ctx = moderngl.create_context(standalone=True, require=330)
        self.programs = {}
        self.quad = self.ctx.buffer(np.array([-1, -1, 3, -1, -1, 3], "f4"))

    def program(self, scene):
        if scene not in self.programs:
            started = time.time()
            prog = self.ctx.program(
                vertex_shader="#version 330\nin vec2 v; void main(){ gl_Position=vec4(v,0,1); }",
                fragment_shader=f"#version 330\n#define SCENE {scene}\n{SHADER}",
            )
            vao = self.ctx.simple_vertex_array(prog, self.quad, "v")
            self.programs[scene] = (prog, vao)
            print(f"  compiled scene {scene} in {time.time() - started:.1f}s", flush=True)
        return self.programs[scene]

    def render(self, scene, size, cam, target, zoom, t=0.0, opts=(), spp=32, shift=(0, 0), gain=1.0, full=None):
        prog, vao = self.program(scene)
        tex = self.ctx.texture(size, 4, dtype="f4")
        fbo = self.ctx.framebuffer([tex])
        fbo.use()
        fbo.clear()
        values = {"R": full or size, "C": shift, "T": t, "camP": cam, "camT": target, "fov": zoom,
                  "P": list(opts) + [0.0] * (12 - len(opts))}
        for name, value in values.items():
            if name in prog:
                prog[name].value = value
        self.ctx.enable(moderngl.BLEND)
        self.ctx.blend_func = moderngl.ONE, moderngl.ONE
        for sample in range(spp):
            prog["F"].value = sample + 1
            vao.render()
            self.ctx.finish()
        data = np.frombuffer(tex.read(), "f4").reshape(size[1], size[0], 4)[::-1] / spp
        fbo.release()
        tex.release()
        return develop(data * [gain, gain, gain, 1])


def render_tiled(studio, scene, size, step=480, **view):
    """Large pictures are drawn in squares: one huge draw call can exceed the graphics driver's time limit."""
    picture = Image.new("RGB", size)
    for top in range(0, size[1], step):
        for left in range(0, size[0], step):
            box = min(step, size[0] - left), min(step, size[1] - top)
            below = size[1] - top - box[1]  # OpenGL counts rows from the bottom
            tile = studio.render(scene, box, shift=(-left / size[1], -below / size[1]), full=size, **view)
            picture.paste(tile.convert("RGB"), (left, top))
    return picture


def develop(data):
    """Linear light -> film-like sRGB image with straight alpha."""
    alpha = np.clip(data[..., 3:], 0, 1)
    rgb = data[..., :3] / np.maximum(alpha, 1e-4) * 0.56
    rgb = rgb * (2.51 * rgb + 0.03) / (rgb * (2.43 * rgb + 0.59) + 0.14)  # ACES curve
    rgb = np.clip(rgb, 0, 1) ** (1 / 2.2)
    return Image.fromarray((np.concatenate([rgb, alpha], -1) * 255 + 0.5).astype("u1"), "RGBA")


# ---- cameras -------------------------------------------------------------
MUG = dict(cam=(0, 5.0, 6.3), target=(0, .92, 0), zoom=1.9)
BROWNIE = dict(cam=(0, 3.9, 7.2), target=(0, .72, 0), zoom=1.62)
DIP = dict(cam=(0, 3.9, 7.0), target=(0, 1.55, 0), zoom=1.85)
WAFFLE = dict(cam=(0, 4.3, 7.0), target=(0, .95, 0), zoom=1.6)
GLASS = dict(cam=(0, 3.3, 9.0), target=(0, 1.85, 0), zoom=1.95)

ANIMATIONS = {  # name: (scene, camera, seconds, options, first second)
    "coffee": (1, MUG, 4.8, (0, 0, 0, 0), 0.0),
    "brownie": (2, BROWNIE, 5.2, (0, 1), 0.0),
    "dip": (3, DIP, 6.0, (), 0.0),
    "waffle": (4, WAFFLE, 6.4, (0, 1, 1, 1, 0, 0, 0, 1), 0.0),
}
STILLS = {  # menu photography
    "bloom_latte": (1, MUG, (0, 0, 0, 1)),
    "espresso_beam": (1, dict(cam=(0, 4.0, 5.6), target=(0, .60, 0), zoom=1.85), (2, 1, 0, 1)),
    "cappuccino_cloud": (1, MUG, (1, 2, 0, 1)),
    "mocha_drip": (1, dict(cam=(0, 3.9, 7.2), target=(0, 1.18, 0), zoom=1.95), (0, 1, 1, 1)),
    "iced_caramel": (5, GLASS, (0, 0, 1)),
    "cold_coffee": (5, dict(GLASS, target=(0, 2.0, 0), zoom=1.8), (1, 1, 0)),
    "midnight_fudge": (2, BROWNIE, (1, 0, 0, 0, 0, 0, 0, 1)),
    "walnut_beam": (2, BROWNIE, (1, 0, 1, 0, 0, 1)),
    "molten_pour": (2, BROWNIE, (1, 1)),
    "brownie_mode": (2, dict(BROWNIE, target=(0, .98, 0), zoom=1.6), (1, 0, 0, 1)),
    "blondie": (2, BROWNIE, (1, 0, 0, 0, 1, 1)),
    "berry_brownie": (2, dict(BROWNIE, target=(0, .85, 0)), (1, 1, 0, 0, 0, 0, 1)),
    "golden_classic": (4, WAFFLE, (1, 2, 0, 0, 0, 0, 1)),
    "chocolate_flood": (4, WAFFLE, (1, 1, 0, 0, 0, 0, 0, 1)),
    "strawberry_bloom": (4, dict(WAFFLE, target=(0, 1.1, 0), zoom=1.55), (1, 1, 1, 1, 0, 0, 0, 1)),
    "blueberry_cream": (4, WAFFLE, (1, 0, 0, 0, 0, 1, 0, 0, 1)),
    "cocoa_waffle": (4, dict(WAFFLE, target=(0, 1.1, 0)), (1, 2, 1, 0, 1)),
    "berry_waffle": (4, WAFFLE, (1, 0, 0, 1, 0, 1)),
}
SPRITES = {"bean": 6, "strawberry": 7, "chunk": 8}
CAFE = dict(cam=(2.6, 1.95, 6.3), target=(-.55, 1.72, -1.6), zoom=1.12)


def save(image, path, quality=86):
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, "WEBP", quality=quality, method=5, alpha_quality=90)


def steam_frames(count=72, size=(300, 420)):
    """Seamlessly looping wisps: smooth value noise, domain warped, cross-faded."""
    rng = np.random.default_rng(7)
    lattice = rng.random((64, 64, 32)).astype("f4")

    def noise(x, y, z):
        xi, yi, zi = (np.floor(v).astype(int) for v in (x, y, z))
        xf, yf, zf = x - xi, y - yi, z - zi
        xf, yf, zf = (v * v * (3 - 2 * v) for v in (xf, yf, zf))
        total = 0
        for a in (0, 1):
            for b in (0, 1):
                for c in (0, 1):
                    weight = (xf if a else 1 - xf) * (yf if b else 1 - yf) * (zf if c else 1 - zf)
                    total = total + weight * lattice[(xi + a) % 64, (yi + b) % 64, (zi + c) % 32]
        return total

    w, h = size
    yy, xx = np.mgrid[0:h, 0:w].astype("f4")
    x, up = xx / w - .5, 1 - yy / h

    def density(t):
        sway = (noise(up * 2.4 - t * 1.0 + 9, up * 0 + 3.3, up * 0 + t * .35) - .5) * .55 * up ** 1.1
        px = x - sway
        warp = noise(px * 5 + 20, up * 3 - t * 1.5 + 50, px * 0 + t * .4) - .5
        a = noise(px * 9 + warp * 3.4 + 20, up * 2.6 - t * 1.7 + 60, px * 0 + t * .3)
        ridge = np.clip(1 - np.abs(a - .5) * 6.5, 0, 1) ** 2
        body = noise(px * 4 + 7, up * 2 - t * 1.4 + 40, px * 0 + 2.2)
        width = .13 + .20 * up
        mask = np.exp(-(px / width) ** 2) * np.clip(up * 7, 0, 1) * np.clip((1 - up) * 1.45, 0, 1) ** 1.5
        return (ridge * .8 + body * .32) * mask

    loop = count / FPS
    for i in range(count):
        t = i / FPS
        k = i / count
        yield Image.fromarray((np.clip(density(t + loop) * (1 - k) + density(t) * k, 0, 1) * 235).astype("u1"), "L")


def main(wanted):
    studio = Studio()
    go = lambda name: not wanted or name in wanted
    for name, (scene, cam, seconds, opts, first) in ANIMATIONS.items():
        if go(name):
            count, started = int(seconds * FPS), time.time()
            for i in range(count):
                side = 720 if name == "dip" else 900
                frame = studio.render(scene, (side, side), t=first + i / FPS, opts=opts, spp=32, **cam)
                save(frame, OUT / "frames" / name / f"{i:03d}.webp")
            print(f"{name}: {count} frames, {time.time() - started:.0f}s", flush=True)
    if go("menu"):
        for name, (scene, cam, opts) in STILLS.items():
            image = studio.render(scene, (840, 840), opts=opts, spp=110, t=9, **cam)
            save(image.resize((600, 600), Image.LANCZOS), OUT / "menu" / f"{name}.webp", 90)
            print("still", name, flush=True)
    if go("sprites"):
        for name, scene in SPRITES.items():
            for i in range(24):
                image = studio.render(scene, (400, 400), (0, 0, 6), (0, 0, 0), 2.6, t=i / 24, spp=48)
                save(image.resize((200, 200), Image.LANCZOS), OUT / "sprites" / name / f"{i:02d}.webp", 88)
            print("sprite", name, flush=True)
    if go("cafe"):
        image = render_tiled(studio, 9, (1920, 960), spp=160, gain=1.5, **CAFE)
        image.save(OUT / "cafe.jpg", quality=92)
        print("cafe", flush=True)
    if go("steam"):
        for i, frame in enumerate(steam_frames()):
            path = OUT / "sprites" / "steam" / f"{i:02d}.webp"
            save(frame.convert("RGB"), path, 80)
        print("steam", flush=True)


if __name__ == "__main__":
    main(set(sys.argv[1:]))
