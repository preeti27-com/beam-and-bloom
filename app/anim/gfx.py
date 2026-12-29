"""Small drawing toolbox: colours, easing, fonts and glassy Pillow shapes."""
import math
import tkinter.font as tkfont
from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from app import config as c


# ---- numbers and colours -------------------------------------------------------
def clamp(v, low=0.0, high=1.0):
    return low if v < low else high if v > high else v


def ease_out(p):
    return 1 - (1 - clamp(p)) ** 3


def ease_in_out(p):
    p = clamp(p)
    return 4 * p ** 3 if p < .5 else 1 - (-2 * p + 2) ** 3 / 2


def ease_back(p):
    p = clamp(p) - 1
    return 1 + 2.4 * p ** 3 + 1.4 * p ** 2


def rgb(color):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5)) if isinstance(color, str) else tuple(color[:3])


def mix(a, b, p):
    a, b, p = rgb(a), rgb(b), clamp(p)
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * p) for x, y in zip(a, b))


# ---- fonts -----------------------------------------------------------------------
# role: (Tk families to try, Pillow files to try, optional variable-font axes)
FONT_CHOICES = {
    "display": (("Sitka Display", "Georgia", "Playfair Display", "DejaVu Serif"), ("SitkaVF.ttf", "georgia.ttf", "Georgia.ttf", "DejaVuSerif.ttf"), (400, 27)),
    "italic": (("Sitka Display", "Georgia", "Playfair Display", "DejaVu Serif"), ("SitkaVF-Italic.ttf", "georgiai.ttf", "Georgia Italic.ttf", "DejaVuSerif-Italic.ttf"), (400, 27)),
    "body": (("Segoe UI", "Helvetica Neue", "DejaVu Sans"), ("segoeui.ttf", "Helvetica.ttc", "DejaVuSans.ttf"), None),
    "strong": (("Segoe UI Semibold", "Helvetica Neue", "DejaVu Sans"), ("seguisb.ttf", "Helvetica.ttc", "DejaVuSans-Bold.ttf"), None),
}


@lru_cache(maxsize=None)
def family(role):
    installed = set(tkfont.families())
    return next((f for f in FONT_CHOICES[role][0] if f in installed), "TkDefaultFont")


def tk_font(role, pixels):
    return (family(role), -max(1, round(pixels)), "italic" if role == "italic" else "normal")


@lru_cache(maxsize=None)
def pil_font(role, pixels):
    for file in FONT_CHOICES[role][1]:
        try:
            font = ImageFont.truetype(file, max(1, round(pixels)))
        except OSError:
            continue
        try:
            axes = FONT_CHOICES[role][2]
            if axes and file.startswith("SitkaVF"):
                named = {a["name"] if isinstance(a["name"], str) else a["name"].decode(): a for a in font.get_variation_axes()}
                font.set_variation_by_axes([axes[0] if "eight" in name else axes[1] for name in named])
        except (OSError, NotImplementedError):
            pass
        return font
    return ImageFont.load_default(max(1, round(pixels)))


def wrap(text, font, width):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if line and font.getlength(trial) > width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line] if line else lines


# ---- shapes ------------------------------------------------------------------------
@lru_cache(maxsize=256)
def round_mask(w, h, r):
    """Anti-aliased rounded rectangle mask."""
    k = 3
    m = Image.new("L", (w * k, h * k))
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * k - 1, h * k - 1), r * k, fill=255)
    return m.resize((w, h), Image.LANCZOS)


@lru_cache(maxsize=64)
def soft_shadow(w, h, r, blur, strength):
    pad = blur * 2
    m = Image.new("L", (w + pad * 2, h + pad * 2))
    m.paste(round_mask(w, h, r), (pad, pad))
    return m.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * strength))


def outline(w, h, r, width=1):
    """Thin ring that follows a rounded rectangle."""
    inner = Image.new("L", (w, h))
    if w > 2 * width and h > 2 * width:
        inner.paste(round_mask(w - 2 * width, h - 2 * width, max(0, r - width)), (width, width))
    return ImageChops.subtract(round_mask(w, h, r), inner)


def glass(frame, box, radius, tint=c.CREAM, amount=.16, edge=.45):
    """Real frosted glass: blurs whatever is already painted behind the panel."""
    x0, y0, x1, y1 = (int(v) for v in box)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(frame.width, x1), min(frame.height, y1)
    w, h = x1 - x0, y1 - y0
    if w < 8 or h < 8:
        return
    behind = frame.crop((x0, y0, x1, y1))
    small = behind.resize((max(1, w // 10), max(1, h // 10)), Image.BOX).filter(ImageFilter.GaussianBlur(1.6))
    pane = Image.blend(small.resize((w, h), Image.BICUBIC), Image.new("RGB", (w, h), rgb(tint)), amount)
    frame.paste(pane, (x0, y0), round_mask(w, h, radius))
    ring = outline(w, h, radius, max(1, radius // 16))
    frame.paste(rgb(c.FOAM), (x0, y0), ImageChops.multiply(ring, _sheen(w, h, edge)))


@lru_cache(maxsize=32)
def _sheen(w, h, edge):
    """Brighter at the top-left, the way a glass edge catches light."""
    g = Image.linear_gradient("L").rotate(35, expand=False).resize((w, h))
    return g.point(lambda v: int((255 - v) * edge + 26))


def bloom_points(cx, cy, r, turn=0.0, petals=6, depth=.36, steps=120):
    """The six-petal brand mark as a closed line."""
    pts = []
    for i in range(steps + 1):
        a = 2 * math.pi * i / steps
        k = r * (1 - depth + depth * math.cos(petals * a))
        pts.append((cx + k * math.cos(a + turn), cy + k * math.sin(a + turn)))
    return pts


@lru_cache(maxsize=32)
def bloom_mark(size, color, progress=100):
    """Brand mark; `progress` (0..100) lets it draw itself."""
    k = 4
    s = size * k
    im = Image.new("L", (s, s))
    d = ImageDraw.Draw(im)
    pts = bloom_points(s / 2, s / 2, s * .46, -math.pi / 2)
    count = max(2, int(len(pts) * progress / 100))
    d.line(pts[:count], fill=255, width=max(k, int(s * .035)), joint="curve")
    dot = s * .07 * clamp((progress - 60) / 40)
    d.ellipse((s / 2 - dot, s / 2 - dot, s / 2 + dot, s / 2 + dot), fill=255)
    out = Image.new("RGBA", (size, size), rgb(color) + (0,))
    out.putalpha(im.resize((size, size), Image.LANCZOS))
    return out


def heart(d, cx, cy, s, fill=None, line=None, width=2):
    pts = []
    for i in range(41):
        a = 2 * math.pi * i / 40
        pts.append((cx + s * 16 * math.sin(a) ** 3 / 17,
                    cy - s * (13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)) / 17))
    if fill:
        d.polygon(pts, fill=fill)
    if line:
        d.line(pts, fill=line, width=width, joint="curve")


def star(d, cx, cy, r, fill):
    pts = []
    for i in range(10):
        a, k = math.pi * i / 5 - math.pi / 2, r if i % 2 == 0 else r * .44
        pts.append((cx + k * math.cos(a), cy + k * math.sin(a)))
    d.polygon(pts, fill=fill)


def word_mask(text, role, pixels, stroke=0):
    """Text as a mask; with `stroke` only the outline is kept."""
    font = pil_font(role, pixels)
    l, t, r, b = font.getbbox(text, stroke_width=stroke)
    m = Image.new("L", (int(r - l) + 4, int(b - t) + 4))
    ImageDraw.Draw(m).text((2 - l, 2 - t), text, font=font, fill=255, stroke_width=stroke)
    if stroke:
        inner = Image.new("L", m.size)
        ImageDraw.Draw(inner).text((2 - l, 2 - t), text, font=font, fill=255)
        m = ImageChops.subtract(m, inner)
    return m


def ring_image(size, percent, color, track, bg=None, width=.085):
    """Circular gauge drawn with rounded ends; transparent when bg is None."""
    k = 3
    s = size * k
    im = Image.new("RGB", (s, s), rgb(bg)) if bg else Image.new("RGBA", (s, s), rgb(track) + (0,))
    d = ImageDraw.Draw(im)
    w = int(s * width)
    box = (w // 2 + k, w // 2 + k, s - w // 2 - k, s - w // 2 - k)
    d.arc(box, 0, 360, fill=rgb(track), width=w)
    if percent > .2:
        end = -90 + 3.6 * min(100, percent)
        d.arc(box, -90, end, fill=rgb(color), width=w)
        rad = (box[2] - box[0]) / 2 - w / 2
        for a in (-90, end):
            x, y = s / 2 + rad * math.cos(math.radians(a)), s / 2 + rad * math.sin(math.radians(a))
            d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=rgb(color))
    return im.resize((size, size), Image.LANCZOS)
