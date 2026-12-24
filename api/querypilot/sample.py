import random
import sqlite3
from datetime import date, timedelta
from uuid import uuid4

STARTER = """SELECT
  c.name AS customer,
  c.country,
  COUNT(DISTINCT o.id) AS orders,
  ROUND(SUM(o.total), 2) AS revenue
FROM customers c
JOIN orders o ON c.id = o.customer_id
WHERE o.status = 'completed'
GROUP BY c.id, c.name, c.country
ORDER BY revenue DESC
LIMIT 10;"""


def seed(path):
    if path.exists():
        return
    temp = path.with_name(uuid4().hex + ".db")
    rng = random.Random(752)
    db = sqlite3.connect(temp)
    try:
        db.executescript("""
        CREATE TABLE customers(id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE, country TEXT, created_at DATE);
        CREATE TABLE orders(id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL REFERENCES customers(id), total REAL NOT NULL, status TEXT NOT NULL, created_at DATE);
        CREATE TABLE categories(id INTEGER PRIMARY KEY, name TEXT NOT NULL);
        CREATE TABLE products(id INTEGER PRIMARY KEY, name TEXT NOT NULL, category_id INTEGER REFERENCES categories(id), price REAL NOT NULL);
        CREATE TABLE order_items(id INTEGER PRIMARY KEY, order_id INTEGER REFERENCES orders(id), product_id INTEGER REFERENCES products(id), quantity INTEGER);
        CREATE TABLE payments(id INTEGER PRIMARY KEY, order_id INTEGER REFERENCES orders(id), amount REAL, method TEXT, paid_at DATE);
        CREATE TABLE reviews(id INTEGER PRIMARY KEY, product_id INTEGER REFERENCES products(id), customer_id INTEGER REFERENCES customers(id), rating INTEGER);
        CREATE INDEX idx_orders_customer ON orders(customer_id);
        CREATE INDEX idx_items_order ON order_items(order_id);
        """)
        people = [
            "Ava Bennett",
            "Henry Baker",
            "Sarah Chen",
            "Marcus Reed",
            "Amelia Lewis",
            "Olivia Martin",
            "James Wilson",
            "Sophia Patel",
            "Ethan Brooks",
            "Maya Rodriguez",
            "Noah Kim",
            "Priya Sharma",
            "Alexander Brown",
            "Emma Davis",
            "Leo Fischer",
            "Charlotte Jones",
            "Lucas Silva",
            "Elena Rossi",
            "Zoe Carter",
            "Arjun Rao",
            "Hana Ito",
            "Jack Cooper",
            "Grace Lin",
            "Daniel Park",
            "Avery Scott",
            "Anika Shah",
            "Theo Martin",
            "Mia Williams",
            "Liam Walker",
            "Ella Clark",
        ]
        countries = [
            "United States",
            "Canada",
            "Singapore",
            "United States",
            "Australia",
            "France",
            "United Kingdom",
            "India",
            "Canada",
            "Spain",
            "South Korea",
            "India",
            "United States",
            "Australia",
            "Germany",
            "United Kingdom",
            "Brazil",
            "Italy",
            "Canada",
            "India",
            "Japan",
            "United States",
            "Singapore",
            "South Korea",
            "Canada",
            "India",
            "France",
            "Australia",
            "United Kingdom",
            "United States",
        ]
        db.executemany(
            "INSERT INTO customers VALUES(?,?,?,?,?)",
            [
                (
                    i,
                    n,
                    n.lower().replace(" ", ".") + "@example.org",
                    countries[i - 1],
                    str(date(2024, 1, 1) + timedelta(i * 6)),
                )
                for i, n in enumerate(people, 1)
            ],
        )
        db.executemany(
            "INSERT INTO categories(name) VALUES(?)",
            [(s,) for s in ("Electronics", "Office", "Home", "Travel")],
        )
        products = [
            ("Keyboard", 1, 115.5),
            ("Monitor", 1, 319.0),
            ("Desk lamp", 2, 62.9),
            ("Notebook", 2, 12.5),
            ("Speakers", 1, 147.25),
            ("Coffee mug", 3, 21.99),
            ("Carry-on", 4, 199.5),
            ("Backpack", 4, 85.2),
        ]
        db.executemany(
            "INSERT INTO products(name,category_id,price) VALUES(?,?,?)", products
        )
        for i in range(1, 821):
            customer = rng.randint(1, len(people))
            day = str(date(2025, 1, 1) + timedelta(rng.randrange(520)))
            items = [
                (rng.randint(1, len(products)), rng.randint(1, 3))
                for _ in range(rng.randint(1, 3))
            ]
            total = round(sum(products[p - 1][2] * q for p, q in items), 2)
            status = rng.choices(["completed", "pending", "cancelled"], [8, 1, 1])[0]
            db.execute(
                "INSERT INTO orders VALUES(?,?,?,?,?)",
                (i, customer, total, status, day),
            )
            db.executemany(
                "INSERT INTO order_items(order_id,product_id,quantity) VALUES(?,?,?)",
                [(i, p, q) for p, q in items],
            )
            if status == "completed":
                db.execute(
                    "INSERT INTO payments(order_id,amount,method,paid_at) VALUES(?,?,?,?)",
                    (i, total, rng.choice(["Card", "Bank transfer", "Wallet"]), day),
                )
                db.execute(
                    "INSERT INTO reviews(product_id,customer_id,rating) VALUES(?,?,?)",
                    (items[0][0], customer, rng.randint(2, 5)),
                )
        db.commit()
    finally:
        db.close()
    temp.replace(path)
