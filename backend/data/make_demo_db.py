"""Builds the demo database of "Kirana Cart", a fictional Indian online grocery store.

    python data/make_demo_db.py            # writes data/kirana_cart.db

The data is synthetic but deliberately messy in the ways real company data is, so a
data-analyst agent has house rules to learn:
  * `orders` is a LEGACY table that stopped updating in June 2025; `orders_v2` is current.
  * Money columns (`price`, `unit_price`, `amount`) are stored in PAISE, not rupees.
  * Order status can be delivered / cancelled / returned / pending; only delivered counts.
  * Customers with an email ending in '@kiranacart.test' are internal test accounts.
  * Partial refunds live in a separate `refunds` table.
  * The business reports by Indian financial year (April-March).
Deterministic: the same seed always produces the same database.
"""
import random
import sqlite3
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

SEED = 2026
START = date(2024, 4, 1)
END = date(2026, 11, 30)          # the data's "today"
LEGACY_CUTOFF = date(2025, 6, 30)  # legacy `orders` table stops here

CITIES = ["Mumbai", "Delhi", "Bengaluru", "Pune", "Hyderabad", "Chennai", "Kolkata", "Ahmedabad", "Jaipur", "Lucknow"]
CITY_WEIGHTS = [16, 15, 15, 10, 10, 9, 8, 7, 5, 5]
FIRST = ["Aarav", "Vivaan", "Aditya", "Ishaan", "Rohan", "Kabir", "Ananya", "Diya", "Saanvi", "Priya", "Neha",
         "Arjun", "Meera", "Kavya", "Rahul", "Sneha", "Vikram", "Pooja", "Amit", "Riya", "Karan", "Tanvi"]
LAST = ["Sharma", "Verma", "Iyer", "Reddy", "Patel", "Gupta", "Nair", "Rao", "Khan", "Das", "Mehta", "Joshi"]

PRODUCTS = [  # (name, category, price in rupees)
    ("Basmati Rice 5kg", "Staples", 649), ("Toor Dal 1kg", "Staples", 189), ("Atta 10kg", "Staples", 499),
    ("Sunflower Oil 1L", "Staples", 165), ("Sugar 1kg", "Staples", 52), ("Tea 500g", "Beverages", 285),
    ("Instant Coffee 200g", "Beverages", 449), ("Mango Juice 1L", "Beverages", 110), ("Cola 2L", "Beverages", 95),
    ("Paneer 200g", "Dairy", 95), ("Ghee 1L", "Dairy", 625), ("Curd 400g", "Dairy", 45), ("Butter 500g", "Dairy", 285),
    ("Bananas 1 dozen", "Fresh", 60), ("Onions 1kg", "Fresh", 40), ("Tomatoes 1kg", "Fresh", 35),
    ("Apples 1kg", "Fresh", 180), ("Detergent 2kg", "Household", 399), ("Dishwash Gel 750ml", "Household", 199),
    ("Floor Cleaner 1L", "Household", 189), ("Mixer Grinder", "Electronics", 3299), ("Electric Kettle", "Electronics", 1199),
    ("LED Bulb 9W (pack of 4)", "Electronics", 349), ("Namkeen 400g", "Snacks", 99), ("Biscuits Family Pack", "Snacks", 120),
    ("Dark Chocolate 150g", "Snacks", 175),
]


def _rand_dt(rng: random.Random, d: date) -> str:
    t = datetime(d.year, d.month, d.day, rng.randint(7, 22), rng.randint(0, 59), rng.randint(0, 59))
    return t.strftime("%Y-%m-%d %H:%M:%S")


def build(path: Path) -> Path:
    rng = random.Random(SEED)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    con = sqlite3.connect(path)
    cur = con.cursor()
    cur.executescript("""
    CREATE TABLE customers (
        customer_id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL,
        city TEXT NOT NULL, signup_date TEXT NOT NULL);
    CREATE TABLE products (
        product_id INTEGER PRIMARY KEY, name TEXT NOT NULL, category TEXT NOT NULL,
        price INTEGER NOT NULL);
    CREATE TABLE orders (
        order_id INTEGER PRIMARY KEY, customer_id INTEGER, order_date TEXT,
        total REAL, status TEXT);
    CREATE TABLE orders_v2 (
        order_id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL REFERENCES customers,
        created_at TEXT NOT NULL, status TEXT NOT NULL, channel TEXT NOT NULL);
    CREATE TABLE order_items (
        order_id INTEGER NOT NULL REFERENCES orders_v2, product_id INTEGER NOT NULL REFERENCES products,
        quantity INTEGER NOT NULL, unit_price INTEGER NOT NULL);
    CREATE TABLE refunds (
        refund_id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES orders_v2,
        amount INTEGER NOT NULL, refunded_at TEXT NOT NULL);
    """)

    # products (price in paise)
    cur.executemany("INSERT INTO products VALUES (?,?,?,?)",
                    [(i, n, c, p * 100) for i, (n, c, p) in enumerate(PRODUCTS, 1)])

    # customers: 1800 real + 40 internal test accounts
    customers = []
    span = (END - START).days
    for cid in range(1, 1841):
        first, last = rng.choice(FIRST), rng.choice(LAST)
        test = cid > 1800
        email = (f"qa.bot{cid}@kiranacart.test" if test
                 else f"{first.lower()}.{last.lower()}{cid}@{rng.choice(['gmail.com', 'yahoo.in', 'outlook.com'])}")
        # QA bot accounts exist from launch day; real customers join over time
        signup = START if test else START + timedelta(days=rng.randint(0, span - 30))
        city = rng.choices(CITIES, CITY_WEIGHTS)[0]
        customers.append((cid, f"{first} {last}", email, city, signup.isoformat(), test))
    cur.executemany("INSERT INTO customers VALUES (?,?,?,?,?)", [c[:5] for c in customers])

    # orders: real customers order now and then; test bots order a lot (load tests)
    order_id, refund_id = 100000, 1
    orders, items, refunds, legacy = [], [], [], []
    d = START
    while d <= END:
        growth = 1 + (d - START).days / span          # business grows over time
        festive = 1.6 if d.month in (10, 11) else 1.0  # Diwali season
        n_orders = int(rng.gauss(22, 4) * growth * festive)
        for _ in range(max(n_orders, 0)):
            cust = rng.choice(customers)
            if date.fromisoformat(cust[4]) > d:
                continue
            if cust[5] and rng.random() > 0.15:
                continue
            order_id += 1
            if cust[5]:
                status = "delivered"  # QA bots "complete" orders to test the pipeline
            elif d > END - timedelta(days=4) and rng.random() < 0.6:
                status = "pending"
            else:
                status = rng.choices(["delivered", "cancelled", "returned"], [82, 11, 7])[0]
            channel = rng.choices(["app", "web"], [70, 30])[0]
            created = _rand_dt(rng, d)
            orders.append((order_id, cust[0], created, status, channel))
            total = 0
            for pid in rng.sample(range(1, len(PRODUCTS) + 1), rng.choices([1, 2, 3, 4], [35, 35, 20, 10])[0]):
                qty = rng.choices([1, 2, 3], [70, 22, 8])[0]
                price = PRODUCTS[pid - 1][2] * 100
                if cust[5]:
                    qty *= 5  # bots order in bulk
                items.append((order_id, pid, qty, price))
                total += qty * price
            if status == "delivered" and not cust[5] and rng.random() < 0.06:
                amount = int(total * rng.choice([0.1, 0.25, 0.5, 1.0]))
                when = (datetime.strptime(created, "%Y-%m-%d %H:%M:%S") + timedelta(days=rng.randint(2, 10)))
                refunds.append((refund_id, order_id, amount, when.strftime("%Y-%m-%d %H:%M:%S")))
                refund_id += 1
            if d <= LEGACY_CUTOFF:
                # legacy table: rupees (REAL), different status spelling, no refunds, occasional duplicates
                legacy.append((order_id, cust[0], d.isoformat(), total / 100, status.upper()))
        d += timedelta(days=1)

    cur.executemany("INSERT INTO orders_v2 VALUES (?,?,?,?,?)", orders)
    cur.executemany("INSERT INTO order_items VALUES (?,?,?,?)", items)
    cur.executemany("INSERT INTO refunds VALUES (?,?,?,?)", refunds)
    cur.executemany("INSERT INTO orders VALUES (?,?,?,?,?)", legacy)
    cur.executescript("""
    CREATE INDEX ix_orders_v2_created ON orders_v2(created_at);
    CREATE INDEX ix_orders_v2_customer ON orders_v2(customer_id);
    CREATE INDEX ix_items_order ON order_items(order_id);
    CREATE INDEX ix_refunds_order ON refunds(order_id);
    """)
    con.commit()
    con.close()
    return path


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "kirana_cart.db"
    build(out)
    con = sqlite3.connect(out)
    for t in ("customers", "products", "orders", "orders_v2", "order_items", "refunds"):
        print(f"{t:<12} {con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]:>7} rows")
    print("->", out)
