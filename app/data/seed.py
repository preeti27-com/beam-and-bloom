"""Starter data, written once when the database is empty.

No bookings, visits or occupancy are ever seeded: live numbers start at zero
and only move when customers book or the admin checks people in and out.
"""
from datetime import datetime

TABLES = [  # label, seats, zone, x, y  (x and y are 0..1 positions on the floor plan)
    ("W1", 2, "Window", .10, .17), ("W2", 2, "Window", .10, .39), ("W3", 2, "Window", .10, .61), ("W4", 2, "Window", .10, .83),
    ("G1", 4, "Garden room", .33, .24), ("G2", 4, "Garden room", .33, .52), ("G3", 4, "Garden room", .33, .80),
    ("H1", 4, "Hearth", .57, .80), ("H2", 6, "Hearth", .57, .40), ("H3", 6, "Hearth", .83, .80),
    ("B1", 2, "Coffee bar", .76, .44), ("B2", 2, "Coffee bar", .915, .44),
]

MENU = [  # category, name, description, note, price, image
    ("coffee", "Bloom Latte", "Two slow shots under silk-steamed milk, finished with our six-petal bloom.", "Signature", 240, "bloom_latte"),
    ("coffee", "Espresso Beam", "Short, dense and syrupy, with a caramel-coloured crema.", "Single origin", 160, "espresso_beam"),
    ("coffee", "Cappuccino Cloud", "A deep cup of foam dusted with bitter cocoa.", "Classic", 220, "cappuccino_cloud"),
    ("coffee", "Mocha Drip", "Dark chocolate, espresso and a tower of piped cream.", "Indulgent", 290, "mocha_drip"),
    ("coffee", "Iced Caramel Fall", "Cold milk, burnt caramel and espresso poured in layers.", "Iced", 280, "iced_caramel"),
    ("coffee", "Velvet Cold Coffee", "Blended thick, crowned with cream and one roasted bean.", "Iced", 260, "cold_coffee"),
    ("brownie", "Midnight Fudge", "Crackled top, molten middle and flakes of sea salt.", "Bestseller", 180, "midnight_fudge"),
    ("brownie", "Walnut Beam", "Toasted walnuts under a ribbon of salted caramel.", "Contains nuts", 210, "walnut_beam"),
    ("brownie", "Molten Pour", "Warm brownie, glazed at your table with dark chocolate.", "Signature", 250, "molten_pour"),
    ("brownie", "Brownie à la Mode", "Vanilla bean ice cream melting into a hot fudge square.", "Warm + cold", 280, "brownie_mode"),
    ("brownie", "Caramel Blondie", "Brown butter, white chocolate and a slow caramel drizzle.", "No cocoa", 200, "blondie"),
    ("brownie", "Berry Bloom Brownie", "Glossy ganache and fresh strawberries.", "Seasonal", 270, "berry_brownie"),
    ("waffle", "Golden Classic", "Crisp edges, melting butter and warm caramel syrup.", "Classic", 230, "golden_classic"),
    ("waffle", "Chocolate Flood", "Every pocket filled with dark chocolate, then some.", "Bestseller", 280, "chocolate_flood"),
    ("waffle", "Strawberry Bloom", "Chocolate, vanilla scoop, strawberries and dark shards.", "Signature", 340, "strawberry_bloom"),
    ("waffle", "Blueberry Cream", "Whipped cream and blueberries on a plain golden stack.", "Light", 290, "blueberry_cream"),
    ("waffle", "Cocoa Caramel Stack", "Cocoa waffles, vanilla ice cream and caramel to the plate.", "Indulgent", 320, "cocoa_waffle"),
    ("waffle", "Garden Berry Waffle", "Strawberries, blueberries and nothing to hide behind.", "Fresh", 300, "berry_waffle"),
]

PAIRINGS = [
    ("Espresso Beam", "Midnight Fudge", "Bitter crema cuts straight through dense fudge."),
    ("Velvet Cold Coffee", "Chocolate Flood", "Cold and creamy against hot chocolate and crisp edges."),
    ("Bloom Latte", "Walnut Beam", "Soft milk brings out the toasted walnut."),
    ("Iced Caramel Fall", "Strawberry Bloom", "Caramel and strawberry, the way fairgrounds intended."),
    ("Cappuccino Cloud", "Golden Classic", "Cocoa-dusted foam with butter and syrup: breakfast, solved."),
    ("Mocha Drip", "Caramel Blondie", "Dark chocolate meets brown butter in the middle."),
]

OFFERS = [
    ("Morning Bloom", "coffee", 20, "09:00", "11:00"),
    ("Golden Bloom Hour", "waffle", 25, "16:00", "18:00"),
    ("Last Crumb", "brownie", 30, "21:00", "22:30"),
]

# Clearly labelled as samples in the app, and hidden as soon as three real reviews exist.
SAMPLE_REVIEWS = [
    ("Sample guest A", 5, "This is a sample review. It shows how a guest's words will look here."),
    ("Sample guest B", 5, "Another sample. Real reviews replace these once three guests have written one."),
    ("Sample guest C", 4, "Use the form in your profile to write the first real review."),
]


def fill_empty_tables(db):
    now = datetime.now().isoformat(timespec="seconds")
    if not db.value("SELECT COUNT(*) FROM cafe_tables"):
        for row in TABLES:
            db.run("INSERT INTO cafe_tables (label,seats,zone,x,y) VALUES (?,?,?,?,?)", *row)
    if db.get_setting("seeded"):
        return      # the owner may have deleted items or offers on purpose
    for row in MENU:
        db.run("INSERT INTO menu_items (category,name,description,note,price,image) VALUES (?,?,?,?,?,?)", *row)
    for first, second, reason in PAIRINGS:
        db.run("INSERT INTO pairings (first_id,second_id,reason) SELECT a.id,b.id,? FROM menu_items a, menu_items b "
               "WHERE a.name=? AND b.name=?", reason, first, second)
    for row in OFFERS:
        db.run("INSERT INTO offers (title,category,percent,start,end) VALUES (?,?,?,?,?)", *row)
    for row in SAMPLE_REVIEWS:
        db.run("INSERT INTO reviews (name,rating,text,is_sample,created_at) VALUES (?,?,?,1,?)", *row, now)
    db.set_setting("seeded", now)
