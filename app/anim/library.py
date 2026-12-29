"""Loads and caches the pre-rendered food frames, sprites and menu pictures."""
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

from PIL import Image, ImageFilter

from app import config

FPS = 24
_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="frames")


def _open(path, size=None, mode="RGBA"):
    with Image.open(path) as image:
        image = image.convert(mode)
    if size and image.size != (size, size):
        image = image.resize((size, size), Image.LANCZOS if size < image.width * .8 else Image.BICUBIC)
    return image


@lru_cache(maxsize=160)
def dish(name, size):
    """Menu picture with transparent background."""
    path = config.ASSETS / "menu" / f"{name}.webp"
    return _open(path if path.exists() else config.ASSETS / "menu" / "bloom_latte.webp", size)


def dish_names():
    return sorted(p.stem for p in (config.ASSETS / "menu").glob("*.webp"))


@lru_cache(maxsize=64)
def sprite(kind, size, blur=0):
    """The 24 tumbling poses of a bean, strawberry or chocolate chunk."""
    frames = [_open(p, size) for p in sorted((config.ASSETS / "sprites" / kind).glob("*.webp"))]
    return [f.filter(ImageFilter.GaussianBlur(blur)) for f in frames] if blur else frames


@lru_cache(maxsize=8)
def steam(width, height):
    return [_open(p, mode="L").resize((width, height), Image.BICUBIC)
            for p in sorted((config.ASSETS / "sprites" / "steam").glob("*.webp"))]


@lru_cache(maxsize=2)
def cafe_photo(width, height):
    with Image.open(config.ASSETS / "cafe.jpg") as image:
        image = image.convert("RGB")
    scale = max(width / image.width, height / image.height)
    image = image.resize((round(image.width * scale), round(image.height * scale)), Image.LANCZOS)
    left, top = (image.width - width) // 2, (image.height - height) // 2
    return image.crop((left, top, left + width, top + height))


class Sequence:
    """A film strip decoded a few frames ahead on background threads."""
    AHEAD, KEEP = 6, 12

    def __init__(self, name, size):
        self.paths = sorted((config.ASSETS / "frames" / name).glob("*.webp"))
        if not self.paths:
            raise FileNotFoundError(f"No frames for '{name}'. Run tools/render_assets.py {name}")
        with Image.open(self.paths[0]) as first:       # skip resizing when it's nearly right already
            self.size = first.width if abs(size / first.width - 1) < .09 else size
        self.count = len(self.paths)
        self.jobs = OrderedDict()
        self.last_image = None
        self.prefetch(0)

    def _want(self, i):
        if i not in self.jobs:
            self.jobs[i] = _pool.submit(_open, self.paths[i], self.size)
        self.jobs.move_to_end(i)

    def prefetch(self, i, loop=False):
        for k in range(i, i + self.AHEAD):
            if loop or k < self.count:
                self._want(k % self.count)
        while len(self.jobs) > self.KEEP:
            _, job = self.jobs.popitem(last=False)
            job.cancel()

    def frame(self, i, loop=False):
        """Returns the wanted frame, or the previous one while it is still decoding."""
        i = max(0, min(self.count - 1, i))
        self.prefetch(i, loop)
        job = self.jobs[i]
        if job.done() or self.last_image is None:
            self.last_image = job.result()
        return self.last_image
