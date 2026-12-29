"""A Stage is one live, composited picture on a Tk canvas.

Every tick it copies a background, asks each layer to paint itself with
Pillow, then hands the finished frame to Tk. Because the blending happens in
Pillow, layers get true transparency, blur and glass, which Tk lacks.
"""
import math
import random

from PIL import Image, ImageDraw, ImageTk

from app import config as c
from app.anim import library
from app.anim.gfx import clamp, ease_back, ease_out, glass, rgb, word_mask


class Stage:
    FRAME_TIME = 1 / 30

    def __init__(self, canvas, x, y, width, height, background):
        self.canvas, self.x, self.y = canvas, int(x), int(y)
        self.width, self.height = max(2, int(width)), max(2, int(height))
        self.background = background if isinstance(background, Image.Image) else Image.new("RGB", (self.width, self.height), rgb(background))
        self.layers, self.time, self._since = [], 0.0, 1.0
        self.photo = ImageTk.PhotoImage(self.background)
        self.item = canvas.create_image(self.x, self.y, image=self.photo, anchor="nw")

    def add(self, layer):
        self.layers.append(layer)
        return layer

    def tick(self, dt):
        self.time += dt
        self._since += dt
        if self._since < self.FRAME_TIME * .9:
            return
        self._since = 0.0
        self.paint()

    def paint(self):
        frame = self.background.copy()
        for layer in self.layers:
            layer.paint(frame, self.time)
        self.photo.paste(frame)
        self.last = frame


class Layer:
    """start: stage time (seconds) at which the layer begins."""
    start = 0.0

    def paint(self, frame, t):
        raise NotImplementedError


def faded(image, amount):
    """Copy of an RGBA image with its opacity multiplied."""
    if amount >= .995:
        return image
    image = image.copy()
    image.putalpha(image.getchannel("A").point(lambda v: int(v * amount)))
    return image


class Film(Layer):
    """Plays a pre-rendered sequence: fades and rises in, then holds or loops."""

    def __init__(self, name, cx, bottom, size, start=0.0, loop=False, rise=.10, begin=0.0, speed=1.0):
        self.seq = library.Sequence(name, int(size))
        self.cx, self.bottom, self.size = cx, bottom, self.seq.size
        self.start, self.loop, self.rise, self.begin, self.speed = start, loop, rise, begin, speed
        self.opacity = 1.0

    @property
    def duration(self):
        return self.seq.count / library.FPS / self.speed

    def progress(self, t):
        return clamp((t - self.start) / self.duration)

    def paint(self, frame, t):
        t -= self.start
        if t < 0 or self.opacity <= .01:
            return
        enter = clamp(t / .9)
        at = self.begin + max(0.0, t - (.35 if not self.loop else 0)) * library.FPS * self.speed
        if self.loop:
            i, n = int(at) % self.seq.count, self.seq.count
            image = self.seq.frame(i, loop=True)
            blend = 14                                    # dissolve the end into the start
            if i >= n - blend:
                first = library_first(self.seq)
                image = Image.blend(image, first, (i - (n - blend)) / blend)
        else:
            image = self.seq.frame(int(at))
        y = self.bottom - self.size + (1 - ease_out(enter)) * self.rise * self.size
        image = faded(image, ease_out(enter) * self.opacity)
        if y >= 1:                                            # carry the pouring stream up to the ceiling
            stream = image.crop((0, 0, self.size, 1))
            if stream.getbbox():
                stream = stream.resize((self.size, int(y)))
                frame.paste(stream, (int(self.cx - self.size / 2), 0), stream)
        frame.paste(image, (int(self.cx - self.size / 2), int(y)), image)


def library_first(seq):
    if not hasattr(seq, "first"):
        seq.first = library._open(seq.paths[0], seq.size)
    return seq.first


class Still(Layer):
    """A menu picture that pops in and then floats gently."""

    def __init__(self, name, cx, cy, size, start=0.0, sway=.012):
        self.image = library.dish(name, int(size))
        self.cx, self.cy, self.size, self.start, self.sway = cx, cy, int(size), start, sway

    def paint(self, frame, t):
        t -= self.start
        if t < 0:
            return
        p = clamp(t / .8)
        image, size = self.image, self.size
        if p < 1:
            size = max(8, int(self.size * (.72 + .28 * ease_back(p))))
            image = faded(image.resize((size, size), Image.BILINEAR), ease_out(p * 1.6))
        y = self.cy + math.sin(t * 1.3) * self.size * self.sway * p
        frame.paste(image, (int(self.cx - size / 2), int(y - size / 2)), image)


class Steam(Layer):
    def __init__(self, cx, bottom, width, height, start=0.0, strength=.75, color=c.FOAM):
        self.frames = library.steam(int(width), int(height))
        self.x, self.y = int(cx - width / 2), int(bottom - height)
        self.start, self.strength, self.color = start, strength, rgb(color)

    def paint(self, frame, t):
        t -= self.start
        if t < 0:
            return
        k = self.strength * clamp(t / 2.2)
        mask = self.frames[int(t * library.FPS) % len(self.frames)].point(lambda v: int(v * k))
        frame.paste(self.color, (self.x, self.y), mask)


class Drift(Layer):
    """Tumbling food at three depths; far and near pieces are out of focus.

    `part` (0..1) pushes the pieces outwards from the middle, so something can
    appear *through* them.
    """
    DEPTHS = ((.46, 1.2, .55), (.72, 0, .85), (1.25, 3.0, 1.35))     # size, blur, speed

    def __init__(self, kinds, count, width, height, scale=1.0, size=92, fall=46, near=True, keep_clear=None, seed=3):
        rng = random.Random(seed)
        self.width, self.height, self.fall, self.scale = width, height, fall * scale, scale
        self.part, self.opacity, self.pieces = 0.0, 1.0, []
        self.keep_clear = keep_clear                                   # (x0, x1) band that near pieces avoid
        for i in range(count):
            depth = 2 if near and i % 9 == 0 else i % 2
            k, blur, speed = self.DEPTHS[depth]
            kind = kinds[i % len(kinds)]
            px = max(8, int(size * scale * k * rng.choice((.85, 1.0))))
            frames = library.sprite(kind, px, blur * scale if blur else 0)
            self.pieces.append([rng.random(), rng.random(), speed * rng.uniform(.8, 1.2), rng.random() * 24,
                                rng.choice((-1, 1)) * rng.uniform(2.5, 6), frames, rng.random() * 6.28, depth])

    def paint(self, frame, t, depths=(0, 1, 2)):
        for x, y, speed, pose, spin, frames, phase, depth in self.pieces:
            if depth not in depths:
                continue
            size = frames[0].width
            travel = self.height + size * 2
            py = (y * travel + t * self.fall * speed) % travel - size * 1.5
            px = x * self.width + math.sin(t * .5 + phase) * 14 * self.scale
            if self.part:
                away = (px / self.width - .5) * 2
                px += math.copysign(max(0.0, 1 - abs(away)) ** 1.4 * self.width * .30 * self.part, away or 1)
            if self.keep_clear and self.keep_clear[0] < px < self.keep_clear[1]:
                continue
            image = frames[int(pose + t * spin) % 24]
            if self.opacity < .99:
                image = faded(image, self.opacity)
            frame.paste(image, (int(px - size / 2), int(py)), image)


class Front(Layer):
    """Paints only the near pieces of a Drift, so they pass in front of the food."""

    def __init__(self, drift):
        self.drift = drift

    def paint(self, frame, t):
        self.drift.paint(frame, t, depths=(2,))


class Back(Front):
    def paint(self, frame, t):
        self.drift.paint(frame, t, depths=(0, 1))


class Ghost(Layer):
    """Huge serif word behind the food; slides with time and scroll."""

    def __init__(self, text, cx, cy, pixels, color, start=0.0, role="italic", max_width=None):
        mask = word_mask(text, role, pixels)
        if max_width and mask.width > max_width:
            mask = mask.resize((int(max_width), int(mask.height * max_width / mask.width)), Image.LANCZOS)
        self.mask, self.color = mask, rgb(color)
        self.cx, self.cy, self.start, self.shift, self.opacity = cx, cy, start, 0.0, 1.0

    def paint(self, frame, t):
        t -= self.start
        if t < 0 or self.opacity <= .01:
            return
        p = ease_out(t / 1.4) * self.opacity
        mask = self.mask if p > .995 else self.mask.point(lambda v: int(v * p))
        x = self.cx - mask.width / 2 + (1 - p) * mask.width * .10 + self.shift
        frame.paste(self.color, (int(x), int(self.cy - mask.height / 2)), mask)


class Glass(Layer):
    def __init__(self, box, radius, amount=.16, tint=c.CREAM, start=0.0):
        self.box, self.radius, self.amount, self.tint, self.start = box, int(radius), amount, tint, start

    def paint(self, frame, t):
        if t >= self.start:
            glass(frame, self.box, self.radius, self.tint, self.amount * ease_out((t - self.start) / .8))


class Dust(Layer):
    """Motes floating through the sun beams of the café picture."""

    def __init__(self, width, height, scale, count=60, seed=5):
        rng = random.Random(seed)
        self.w, self.h, self.s = width, height, scale
        self.motes = [(rng.random(), rng.random(), rng.uniform(.6, 1.9), rng.random() * 6.28, rng.uniform(.4, 1)) for _ in range(count)]

    def paint(self, frame, t):
        d = ImageDraw.Draw(frame, "RGBA")
        for x, y, r, phase, speed in self.motes:
            px = (x + math.sin(t * .13 * speed + phase) * .03 + t * .004 * speed) % 1 * self.w
            py = (y - t * .008 * speed) % 1 * self.h
            a = int(120 * (.5 + .5 * math.sin(t * speed + phase)))
            r *= self.s
            d.ellipse((px - r, py - r, px + r, py + r), fill=(255, 214, 150, a))
