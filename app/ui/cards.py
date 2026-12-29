"""Product cards and other pictures that react to the mouse."""
from functools import lru_cache

from PIL import Image, ImageDraw, ImageTk

from app import config as c
from app.anim import library
from app.anim.gfx import heart, mix, outline, pil_font, rgb, round_mask, soft_shadow, star, wrap


def money(amount):
    return f"{c.CURRENCY}{amount:,}"


def draw_price(d, x, y, amount, size, ink):
    """The rupee sign isn't in every display font, so it uses the text font."""
    sign, number = pil_font("body", size * .82), pil_font("display", size)
    base = y + size
    d.text((x, base), c.CURRENCY, font=sign, fill=ink, anchor="ls")
    x += sign.getlength(c.CURRENCY) + size * .08
    d.text((x, base), f"{amount:,}", font=number, fill=ink, anchor="ls")
    return x + number.getlength(f"{amount:,}")


class ProductCard:
    """Food lifts and grows on hover; the heart saves a favourite."""
    W, H = 262, 372

    def __init__(self, page, x, y, item, bg, reveal=0.0, dark=False):
        self.page, self.item, self.bg, self.dark = page, item, bg, dark
        s = page.scale_factor
        self.s, self.w, self.h, self.pad = s, round(self.W * s), round(self.H * s), round(22 * s)
        self.liked = page.app.is_favourite(item["id"])
        self.x, self.y = round(page.u(x)) - self.pad, round(page.u(y)) - self.pad
        size = (self.w + 2 * self.pad, self.h + 2 * self.pad)
        self.flat = Image.new("RGB", size, rgb(bg))
        self.text = self._labels()
        self.photo = ImageTk.PhotoImage(self.flat)
        page.keep.append(self.photo)
        self.canvas_item = page.create_image(self.x, self.y, image=self.photo, anchor="nw")
        self.level = 0.0
        x0, y0 = self.x + self.pad, self.y + self.pad
        page.hot((x0, y0, x0 + self.w, y0 + self.h), self._open, self.draw)
        r = round(20 * s)
        hx, hy = x0 + self.w - round(30 * s), y0 + round(30 * s)
        page.hot((hx - r, hy - r, hx + r, hy + r), self._like, self.draw)
        page._reveal(self.y, reveal, self._appear)

    def _open(self):
        self.page.app.open_item(self.item["id"])

    def _like(self):
        result = self.page.app.toggle_favourite(self.item["id"])
        if result is not None:
            self.liked = result
            self.text = self._labels()
            self.draw(self.level)

    def _appear(self, p):
        if p == 0:
            return                                         # still below the fold: nothing to draw yet
        if not hasattr(self, "resting"):
            self.resting = self.compose(0.0)
        image = self.resting
        self.page.coords(self.canvas_item, self.x, self.y + self.page.u(44) * (1 - p))
        self.photo.paste(image if p > .99 else Image.blend(self.flat, image, p))

    def draw(self, level):
        self.level = level
        self.photo.paste(self.compose(level))

    def _labels(self):
        """Everything that doesn't move, drawn once on a transparent sheet."""
        s, item = self.s, self.item
        ink, soft, accent = (c.FOAM, c.SAND, c.GOLD) if self.dark else (c.ESPRESSO, c.LATTE, c.CARAMEL)
        sheet = Image.new("RGBA", (self.w, self.h))
        d = ImageDraw.Draw(sheet)
        left, right = 20 * s, self.w - 20 * s
        d.text((left, 24 * s), item["note"], font=pil_font("strong", 12 * s), fill=accent)
        d.text((left, 226 * s), item["name"], font=pil_font("display", (23 if len(item["name"]) < 19 else 20) * s), fill=ink)
        font = pil_font("body", 13 * s)
        for i, line in enumerate(wrap(item["description"], font, right - left)[:3]):
            d.text((left, (260 + i * 18) * s), line, font=font, fill=soft)
        y = 326 * s
        if item["available"]:
            end = draw_price(d, left, y, item["now_price"], 23 * s, ink)
            if item["now_price"] != item["price"]:
                x = end + 9 * s
                small = pil_font("body", 13 * s)
                old = money(item["price"])
                d.text((x, y + 8 * s), old, font=small, fill=soft)
                d.line((x, y + 17 * s, x + small.getlength(old), y + 17 * s), fill=soft, width=max(1, round(s)))
                d.text((x + small.getlength(old) + 9 * s, y + 8 * s), f"-{item['offer']['percent']}%", font=pil_font("strong", 13 * s), fill=accent)
        else:
            d.text((left, y + 4 * s), "Back soon", font=pil_font("strong", 15 * s), fill=c.BERRY if not self.dark else c.GOLD)
        k = 4                                              # super-sampled heart
        big = Image.new("RGBA", (round(30 * s) * k,) * 2)
        mid = big.width / 2
        heart(ImageDraw.Draw(big), mid, mid, 10 * s * k, fill=c.BERRY if self.liked else None,
              line=c.BERRY if self.liked else soft, width=round(1.5 * s * k))
        big = big.resize((round(30 * s),) * 2, Image.LANCZOS)
        sheet.alpha_composite(big, (self.w - round(45 * s), round(15 * s)))
        return sheet

    def compose(self, level):
        s, pad = self.s, self.pad
        image = self.flat.copy()
        lift = round(7 * s * level)
        shadow = soft_shadow(self.w, self.h, round(24 * s), round(11 * s), .20 if not self.dark else .55)
        strength = .55 + .45 * level
        image.paste(rgb(c.ESPRESSO if not self.dark else "#0c0503"), (0, round(9 * s)), shadow.point(lambda v: int(v * strength)))
        panel = rgb(mix(c.MOCHA, "#4d3021", level) if self.dark else mix(c.FOAM, "#fff6e6", level))
        mask = round_mask(self.w, self.h, round(24 * s))
        image.paste(panel, (pad, pad - lift), mask)
        if self.dark:
            image.paste(rgb(c.BARK), (pad, pad - lift), outline(self.w, self.h, round(24 * s), max(1, round(s))))
        size = round(214 * s * (1 + .10 * level)) // 2 * 2
        food = library.dish(self.item["image"], size)
        fx, fy = pad + self.w // 2 - size // 2, pad + round(118 * s) - size // 2 - round(lift * 1.8)
        if not self.item["available"]:
            food = Image.blend(food, Image.merge("RGBA", (*(food.convert("L"),) * 3, food.getchannel("A"))), .8)
        image.paste(food, (fx, fy), food)
        image.paste(self.text, (pad, pad - lift), self.text)
        return image


@lru_cache(maxsize=32)
def review_card(w, h, s, name, rating, text, sample, bg):
    """Static picture for one guest review."""
    pad = round(20 * s)
    image = Image.new("RGB", (w + 2 * pad, h + 2 * pad), rgb(bg))
    image.paste(rgb(c.ESPRESSO), (0, round(7 * s)), soft_shadow(w, h, round(22 * s), pad // 2, .16))
    image.paste(rgb(c.FOAM), (pad, pad), round_mask(w, h, round(22 * s)))
    k = 3
    stars = Image.new("RGBA", (round(130 * s) * k, round(24 * s) * k))
    d = ImageDraw.Draw(stars)
    for i in range(5):
        star(d, (12 + i * 23) * s * k, 12 * s * k, 9 * s * k, c.CARAMEL if i < rating else c.BEIGE)
    stars = stars.resize((stars.width // k, stars.height // k), Image.LANCZOS)
    image.paste(stars, (pad + round(22 * s), pad + round(24 * s)), stars)
    d = ImageDraw.Draw(image)
    font = pil_font("display", 19 * s)
    for i, line in enumerate(wrap(text, font, w - 48 * s)[:6]):
        d.text((pad + 24 * s, pad + (62 + i * 26) * s), line, font=font, fill=c.ESPRESSO)
    d.text((pad + 24 * s, pad + h - 40 * s), name, font=pil_font("strong", 14 * s), fill=c.BARK)
    if sample:
        d.text((pad + w - 24 * s, pad + h - 40 * s), "Sample", font=pil_font("body", 13 * s), fill=c.LATTE, anchor="ra")
    return image
