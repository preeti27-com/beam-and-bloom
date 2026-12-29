// ---- the café's menu, the same as in the app ----
const MENU = {
  coffee: [
    ["Bloom Latte", "Two slow shots under silk-steamed milk, finished with our six-petal bloom.", "Signature", 240, "bloom_latte"],
    ["Espresso Beam", "Short, dense and syrupy, with a caramel-coloured crema.", "Single origin", 160, "espresso_beam"],
    ["Cappuccino Cloud", "A deep cup of foam dusted with bitter cocoa.", "Classic", 220, "cappuccino_cloud"],
    ["Mocha Drip", "Dark chocolate, espresso and a tower of piped cream.", "Indulgent", 290, "mocha_drip"],
    ["Iced Caramel Fall", "Cold milk, burnt caramel and espresso poured in layers.", "Iced", 280, "iced_caramel"],
    ["Velvet Cold Coffee", "Blended thick, crowned with cream and one roasted bean.", "Iced", 260, "cold_coffee"],
  ],
  brownie: [
    ["Midnight Fudge", "Crackled top, molten middle and flakes of sea salt.", "Bestseller", 180, "midnight_fudge"],
    ["Walnut Beam", "Toasted walnuts under a ribbon of salted caramel.", "Contains nuts", 210, "walnut_beam"],
    ["Molten Pour", "Warm brownie, glazed at your table with dark chocolate.", "Signature", 250, "molten_pour"],
    ["Brownie à la Mode", "Vanilla bean ice cream melting into a hot fudge square.", "Warm + cold", 280, "brownie_mode"],
    ["Caramel Blondie", "Brown butter, white chocolate and a slow caramel drizzle.", "No cocoa", 200, "blondie"],
    ["Berry Bloom Brownie", "Glossy ganache and fresh strawberries.", "Seasonal", 270, "berry_brownie"],
  ],
  waffle: [
    ["Golden Classic", "Crisp edges, melting butter and warm caramel syrup.", "Classic", 230, "golden_classic"],
    ["Chocolate Flood", "Every pocket filled with dark chocolate, then some.", "Bestseller", 280, "chocolate_flood"],
    ["Strawberry Bloom", "Chocolate, vanilla scoop, strawberries and dark shards.", "Signature", 340, "strawberry_bloom"],
    ["Blueberry Cream", "Whipped cream and blueberries on a plain golden stack.", "Light", 290, "blueberry_cream"],
    ["Cocoa Caramel Stack", "Cocoa waffles, vanilla ice cream and caramel to the plate.", "Indulgent", 320, "cocoa_waffle"],
    ["Garden Berry Waffle", "Strawberries, blueberries and nothing to hide behind.", "Fresh", 300, "berry_waffle"],
  ],
};
const OFFERS = [
  { name: "Morning Bloom", what: "coffee", off: 20, from: "09:00", to: "11:00" },
  { name: "Golden Bloom Hour", what: "waffles", off: 25, from: "16:00", to: "18:00" },
  { name: "Last Crumb", what: "brownies", off: 30, from: "21:00", to: "22:30" },
];
const FRAMES = { coffee: 58, brownie: 63, waffle: 77, dip: 72 };           // pictures in each film
const FPS = 12;
const $ = (id) => document.getElementById(id);
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;

// ---- menu cards ----
function showMenu(category) {
  $("cards").innerHTML = MENU[category].map(([name, text, note, price, image], i) => `
    <article class="card" style="--i:${i}"><img src="img/menu/${image}.webp" width="480" height="480" alt="" loading="lazy">
    <small>${note}</small><h3>${name}</h3><p>${text}</p><strong>₹${price}</strong></article>`).join("");
  for (const b of $("tabs").children) b.setAttribute("aria-pressed", b.dataset.cat === category);
}
$("tabs").addEventListener("click", (e) => e.target.dataset.cat && showMenu(e.target.dataset.cat));
showMenu("coffee");

// ---- films: numbered pictures drawn on a canvas ----
class Film {
  constructor(canvas) { this.canvas = canvas; this.pen = canvas.getContext("2d"); this.sets = {}; this.drawn = null; }
  load(name) {
    return this.sets[name] ??= Array.from({ length: FRAMES[name] }, (_, i) => {
      const image = new Image();
      image.src = `img/${name}/${i}.webp`;
      return image;
    });
  }
  ready(name) { return this.load(name).every((image) => image.complete); }
  /** position may lie between two pictures: they are blended, so few pictures still move smoothly */
  draw(name, position, loop = false) {
    const set = this.load(name), first = Math.floor(position) % set.length;
    const second = loop ? (first + 1) % set.length : Math.min(first + 1, set.length - 1);
    const mixing = position % 1, key = name + position.toFixed(2);
    if (!set[first].complete || !set[first].naturalWidth || this.drawn === key) return;
    this.drawn = key;
    const { width, height } = this.canvas;
    this.pen.globalAlpha = 1;
    this.pen.clearRect(0, 0, width, height);
    this.pen.drawImage(set[first], 0, 0, width, height);
    if (mixing > 0.02 && second !== first && set[second].naturalWidth) {
      this.pen.globalAlpha = mixing;
      this.pen.drawImage(set[second], 0, 0, width, height);
    }
  }
}

const ACTS = {
  coffee: { ghost: "Bloom", food: ["bean"], hold: 4, label: "Coffee being poured into a cup" },
  brownie: { ghost: "Melt", food: ["chunk", "bean"], hold: 4, label: "Melted chocolate poured over a brownie" },
  waffle: { ghost: "Golden", food: ["strawberry", "chunk"], hold: 4, label: "A waffle topped with chocolate, ice cream and strawberries" },
};
const order = Object.keys(ACTS);
const hero = new Film($("film")), dip = new Film($("dip"));
let act = "coffee", actTime = 0;

function play(name) {
  act = name; actTime = 0;
  $("hero").dataset.act = name;
  $("ghost").textContent = ACTS[name].ghost;
  $("film").setAttribute("aria-label", ACTS[name].label);
  document.querySelector(".drip").style.setProperty("--base", getComputedStyle($("hero")).getPropertyValue("--base"));
  for (const b of $("acts").children) {
    b.setAttribute("aria-pressed", b.dataset.film === name);
    b.lastElementChild.style.transform = "scaleX(0)";
  }
  hero.load(name);
}
$("acts").addEventListener("click", (e) => {
  const button = e.target.closest("button");
  if (button) play(button.dataset.film);
});

function heroFrame(dt) {
  const last = FRAMES[act] - 1;
  if (still) { hero.draw(act, last); return; }
  if (!hero.ready(act)) { hero.draw(act, 0); return; }
  actTime += dt;
  hero.draw(act, Math.min(last, actTime * FPS));
  const total = last / FPS + ACTS[act].hold;
  document.querySelector(`[data-film=${act}] i`).style.transform = `scaleX(${Math.min(1, actTime / total)})`;
  const next = order[(order.indexOf(act) + 1) % order.length];
  if (actTime > 1) hero.load(next);
  if (actTime > total) play(next);
}

let dipTime = 0;
function dipFrame(dt) {
  if (!still && dip.ready("dip")) dipTime += dt;
  dip.draw("dip", still ? Math.floor(FRAMES.dip * 0.7) : dipTime * FPS % FRAMES.dip, true);
}

// ---- beans, chocolate and strawberries drifting behind the dish ----
const sheets = Object.fromEntries(["bean", "chunk", "strawberry"].map((kind) => {
  const image = new Image();
  image.src = `img/${kind}.webp`;
  return [kind, image];
}));
const pieces = Array.from({ length: innerWidth < 700 ? 12 : 24 }, (_, i) => ({
  x: (i * 0.618) % 1, y: (i * 0.377) % 1, size: 22 + (i * 37 % 40), speed: 0.03 + (i % 5) * 0.012, turn: i * 5, i,
}));
const drift = $("drift"), pen = drift.getContext("2d");
function driftFrame(dt) {
  const ratio = Math.min(devicePixelRatio, 1.5), w = drift.clientWidth, h = drift.clientHeight;
  if (drift.width !== Math.round(w * ratio) || drift.height !== Math.round(h * ratio)) {
    drift.width = Math.round(w * ratio); drift.height = Math.round(h * ratio);
  }
  pen.setTransform(ratio, 0, 0, ratio, 0, 0);
  pen.clearRect(0, 0, w, h);
  for (const p of pieces) {
    p.y += p.speed * dt; p.turn += dt * 9;
    if (p.y > 1.1) p.y = -0.1;
    const sheet = sheets[ACTS[act].food[p.i % ACTS[act].food.length]];
    if (!sheet.naturalWidth) continue;
    const cell = sheet.naturalHeight, count = Math.round(sheet.naturalWidth / cell);
    pen.globalAlpha = 0.45 + p.size / 120;
    pen.drawImage(sheet, (Math.floor(p.turn) % count) * cell, 0, cell, cell, p.x * w + Math.sin(p.y * 6 + p.i) * 18, p.y * h, p.size, p.size);
  }
}

// ---- one clock; only what is on screen moves ----
const seen = new Set();
const watcher = new IntersectionObserver((entries) => {
  for (const e of entries) e.isIntersecting ? seen.add(e.target.id) : seen.delete(e.target.id);
}, { rootMargin: "200px" });
watcher.observe($("hero"));
watcher.observe($("dip"));
let before = performance.now();
function tick(now) {
  const dt = Math.min(0.1, (now - before) / 1000);
  before = now;
  if (seen.has("hero")) { heroFrame(dt); driftFrame(still ? 0 : dt); }
  if (seen.has("dip")) dipFrame(dt);
  requestAnimationFrame(tick);
}
play("coffee");
requestAnimationFrame(tick);

// ---- Bloom Hour, by the visitor's own clock ----
const seconds = (time) => { const [h, m] = time.split(":"); return h * 3600 + m * 60; };
$("offers").innerHTML = OFFERS.map((o) => `<li><b>${o.name}</b>${o.off}% off ${o.what}, ${o.from} to ${o.to}</li>`).join("");
function bloomHour() {
  const d = new Date(), now = d.getHours() * 3600 + d.getMinutes() * 60 + d.getSeconds();
  const live = OFFERS.find((o) => now >= seconds(o.from) && now < seconds(o.to));
  const offer = live ?? OFFERS.find((o) => seconds(o.from) > now) ?? OFFERS[0];
  const left = (seconds(live ? offer.to : offer.from) - now + 86400) % 86400;
  $("offer").textContent = live ? `${offer.name} is on now` : `${offer.name} is next`;
  $("offer-note").textContent = `${offer.off}% off all ${offer.what}, every day from ${offer.from} to ${offer.to}. ${live ? "Time left:" : "Starts in:"}`;
  $("clock").textContent = [left / 3600, left / 60 % 60, left % 60].map((n) => String(Math.floor(n)).padStart(2, "0")).join(":");
}
bloomHour();
setInterval(bloomHour, 1000);
