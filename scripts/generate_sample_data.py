"""Generate large sample e-commerce datasets for POC.

Usage:
  python scripts/generate_sample_data.py

Generates 4 CSV files:
  - customers.csv    (50,000 records)
  - products.csv     (50,000 records)
  - orders.csv       (50,000 records)
  - order_items.csv  (50,000 records)
"""

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

# ── Config ────────────────────────────────────────────────────────────────────
NUM_CUSTOMERS = 50000
NUM_PRODUCTS = 50000
NUM_ORDERS = 50000
NUM_ORDER_ITEMS = 50000
OUTPUT_DIR = Path(__file__).parent.parent / "data" / "sample"

# ── Reference Data ────────────────────────────────────────────────────────────
FIRST_NAMES = [
    "James",
    "John",
    "Robert",
    "Michael",
    "William",
    "David",
    "Richard",
    "Joseph",
    "Thomas",
    "Charles",
    "Mary",
    "Patricia",
    "Jennifer",
    "Linda",
    "Barbara",
    "Elizabeth",
    "Susan",
    "Jessica",
    "Sarah",
    "Karen",
    "Ahmed",
    "Mohamed",
    "Ali",
    "Omar",
    "Hassan",
    "Priya",
    "Anjali",
    "Deepa",
    "Neha",
    "Pooja",
    "Liu",
    "Wei",
    "Fang",
    "Ming",
    "Hui",
    "Carlos",
    "Jose",
    "Juan",
    "Pedro",
    "Luis",
    "Emma",
    "Olivia",
    "Sophia",
    "Isabella",
    "Mia",
]

LAST_NAMES = [
    "Smith",
    "Johnson",
    "Williams",
    "Brown",
    "Jones",
    "Garcia",
    "Miller",
    "Davis",
    "Wilson",
    "Taylor",
    "Anderson",
    "Thomas",
    "Jackson",
    "White",
    "Harris",
    "Martin",
    "Thompson",
    "Young",
    "Robinson",
    "Lewis",
    "Ali",
    "Khan",
    "Ahmed",
    "Hassan",
    "Omar",
    "Kumar",
    "Sharma",
    "Patel",
    "Singh",
    "Gupta",
    "Liu",
    "Wang",
    "Chen",
    "Zhang",
    "Li",
    "Martinez",
    "Lopez",
    "Gonzalez",
    "Rodriguez",
    "Perez",
    "Clark",
    "Hall",
    "Allen",
    "Wright",
]

COUNTRIES = [
    "USA",
    "UK",
    "UAE",
    "India",
    "China",
    "Germany",
    "France",
    "Canada",
    "Australia",
    "Japan",
    "Brazil",
    "Mexico",
    "Singapore",
    "South Korea",
    "Italy",
    "Spain",
    "Netherlands",
    "Sweden",
    "Norway",
]

COUNTRY_WEIGHTS = [30, 10, 8, 12, 8, 5, 5, 4, 4, 3, 2, 2, 2, 1, 1, 1, 1, 0.5, 0.5]

CATEGORIES = {
    "Shoes": ["Running", "Casual", "Formal", "Sports", "Sandals"],
    "Electronics": ["Audio", "Wearables", "Mobile", "Laptop", "Camera"],
    "Clothing": ["Tops", "Bottoms", "Outerwear", "Innerwear", "Activewear"],
    "Beauty": ["Skincare", "Haircare", "Makeup", "Fragrance", "Tools"],
    "Sports": ["Fitness", "Outdoor", "Team Sports", "Water Sports", "Yoga"],
    "Home": ["Furniture", "Kitchen", "Bedding", "Decor", "Lighting"],
    "Books": ["Fiction", "Non-Fiction", "Academic", "Children", "Comics"],
    "Toys": ["Educational", "Action", "Dolls", "Outdoor", "Puzzles"],
}

PRODUCT_ADJECTIVES = [
    "Premium",
    "Classic",
    "Pro",
    "Elite",
    "Ultra",
    "Lite",
    "Max",
    "Plus",
    "Smart",
    "Eco",
    "Deluxe",
    "Sport",
]

PRODUCT_BRANDS = [
    "Nike",
    "Adidas",
    "Apple",
    "Samsung",
    "Sony",
    "LG",
    "Zara",
    "H&M",
    "Levi's",
    "Puma",
    "Reebok",
    "Under Armour",
    "Logitech",
    "Dell",
    "HP",
    "Lenovo",
    "Canon",
    "Nikon",
]

ORDER_STATUSES = [
    "delivered",
    "delivered",
    "delivered",
    "delivered",
    "shipped",
    "shipped",
    "confirmed",
    "pending",
    "cancelled",
    "refunded",
]

DOMAINS = [
    "gmail.com",
    "yahoo.com",
    "outlook.com",
    "hotmail.com",
    "icloud.com",
    "company.com",
    "work.com",
    "email.com",
]


# ── Helpers ───────────────────────────────────────────────────────────────────


def random_date(start: datetime, end: datetime) -> datetime:
    delta = end - start
    return start + timedelta(seconds=random.randint(0, int(delta.total_seconds())))


def random_id(prefix: str, n: int) -> str:
    return f"{prefix}-{str(n).zfill(6)}"


def weighted_choice(choices, weights):
    total = sum(weights)
    r = random.uniform(0, total)
    cumulative = 0
    for choice, weight in zip(choices, weights):
        cumulative += weight
        if r <= cumulative:
            return choice
    return choices[-1]


# ── Generators ────────────────────────────────────────────────────────────────


def generate_customers(n: int) -> list[dict]:
    print(f"Generating {n:,} customers...")
    customers = []
    start = datetime(2020, 1, 1)
    end = datetime(2024, 12, 31)

    for i in range(1, n + 1):
        first = random.choice(FIRST_NAMES)
        last = random.choice(LAST_NAMES)
        domain = random.choice(DOMAINS)
        country = weighted_choice(COUNTRIES, COUNTRY_WEIGHTS)
        created = random_date(start, end)

        customers.append(
            {
                "customer_id": random_id("CUST", i),
                "email": f"{first.lower()}.{last.lower()}{i}@{domain}",
                "first_name": first,
                "last_name": last,
                "country": country,
                "created_at": created.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )

    print(f"  ✓ {n:,} customers generated")
    return customers


def generate_products(n: int) -> list[dict]:
    print(f"Generating {n:,} products...")
    products = []
    category_list = list(CATEGORIES.keys())

    for i in range(1, n + 1):
        category = random.choice(category_list)
        subcategory = random.choice(CATEGORIES[category])
        brand = random.choice(PRODUCT_BRANDS)
        adjective = random.choice(PRODUCT_ADJECTIVES)
        unit_cost = round(random.uniform(5, 500), 2)
        margin = random.uniform(1.3, 3.0)
        unit_price = round(unit_cost * margin, 2)

        products.append(
            {
                "product_id": random_id("PROD", i),
                "product_name": f"{brand} {adjective} {subcategory} {i}",
                "category": category,
                "subcategory": subcategory,
                "unit_cost": unit_cost,
                "unit_price": unit_price,
                "is_active": random.choice(["true", "true", "true", "false"]),
            }
        )

    print(f"  ✓ {n:,} products generated")
    return products


def generate_orders(n: int, customer_ids: list[str]) -> list[dict]:
    print(f"Generating {n:,} orders...")
    orders = []
    start = datetime(2022, 1, 1)
    end = datetime(2024, 12, 31)

    for i in range(1, n + 1):
        customer_id = random.choice(customer_ids)
        status = random.choice(ORDER_STATUSES)
        created = random_date(start, end)
        updated = created + timedelta(hours=random.randint(1, 72))
        total = round(random.uniform(10, 2000), 2)
        discount = (
            round(total * random.uniform(0, 0.3), 2) if random.random() > 0.6 else 0.00
        )

        orders.append(
            {
                "order_id": random_id("ORD", i),
                "customer_id": customer_id,
                "status": status,
                "total_amount": total,
                "discount_amount": discount,
                "created_at": created.strftime("%Y-%m-%d %H:%M:%S"),
                "updated_at": updated.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )

    print(f"  ✓ {n:,} orders generated")
    return orders


def generate_order_items(
    n: int, order_ids: list[str], product_ids: list[str]
) -> list[dict]:
    print(f"Generating {n:,} order items...")
    items = []

    for i in range(1, n + 1):
        quantity = random.randint(1, 5)
        unit_price = round(random.uniform(10, 500), 2)

        items.append(
            {
                "order_item_id": random_id("ITEM", i),
                "order_id": random.choice(order_ids),
                "product_id": random.choice(product_ids),
                "quantity": quantity,
                "unit_price": unit_price,
            }
        )

    print(f"  ✓ {n:,} order items generated")
    return items


# ── Writers ───────────────────────────────────────────────────────────────────


def write_csv(records: list[dict], filename: str) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / filename
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)
    size_mb = path.stat().st_size / 1024 / 1024
    print(f"  ✓ Written to {path} ({size_mb:.1f} MB)")


# ── Main ──────────────────────────────────────────────────────────────────────


def main() -> None:
    print("=" * 60)
    print("AI-SDLC Sample Data Generator")
    print("=" * 60)

    random.seed(42)

    customers = generate_customers(NUM_CUSTOMERS)
    products = generate_products(NUM_PRODUCTS)

    customer_ids = [c["customer_id"] for c in customers]
    product_ids = [p["product_id"] for p in products]

    orders = generate_orders(NUM_ORDERS, customer_ids)
    order_ids = [o["order_id"] for o in orders]
    order_items = generate_order_items(NUM_ORDER_ITEMS, order_ids, product_ids)

    print("\nWriting CSV files...")
    write_csv(customers, "customers.csv")
    write_csv(products, "products.csv")
    write_csv(orders, "orders.csv")
    write_csv(order_items, "order_items.csv")

    print("\n" + "=" * 60)
    print("✓ All files written to data/sample/")
    print(f"  customers.csv   → {NUM_CUSTOMERS:,} records")
    print(f"  products.csv    → {NUM_PRODUCTS:,} records")
    print(f"  orders.csv      → {NUM_ORDERS:,} records")
    print(f"  order_items.csv → {NUM_ORDER_ITEMS:,} records")
    print("=" * 60)
    print("\nNext step:")
    print("  python python/ingestion/load_csv_to_snowflake.py \\")
    print("    --file data/sample/customers.csv \\")
    print("    --table RAW.ECOMMERCE.CUSTOMERS")


if __name__ == "__main__":
    main()
