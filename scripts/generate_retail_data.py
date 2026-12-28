"""Generate once and verify on every run. No database connection required."""
from pathlib import Path
from tempfile import TemporaryDirectory
from decimal import Decimal

import numpy as np
import pandas as pd
from faker import Faker

OUT = Path(__file__).resolve().parents[1] / "data" / "retail_v2"
CITIES = "Chennai Bengaluru Hyderabad Mumbai Delhi Pune Kolkata Ahmedabad Kochi Coimbatore".split()
# Category, example item, reference price in rupees
ITEMS = [
    ("Audio", "Headphones", 1499), ("Computing", "Keyboard", 1299),
    ("Mobile", "Charger", 699), ("Lighting", "Desk lamp", 999),
    ("Furniture", "Chair", 3999), ("Kitchen", "Frying pan", 899),
    ("Bedding", "Bedsheet", 1199), ("Travel", "Backpack", 1599),
    ("Fitness", "Yoga mat", 799), ("Stationery", "Notebook", 99),
    ("Footwear", "Sneakers", 1799), ("Clothing", "Polo shirt", 649),
    ("Storage", "Storage box", 349), ("Bath", "Towel", 499),
    ("Tools", "Tool kit", 1399), ("Toys", "Puzzle", 399),
    ("Appliances", "Kettle", 1299), ("Drinkware", "Bottle", 449),
    ("Decor", "Wall clock", 899), ("Accessories", "Wallet", 599)
]
COUNTS = dict(categories=20, products=500, customers=5000, suppliers=100,
              stores=10, sales_orders=50000, sales_lines=150000, inventory=5000,
              purchase_orders=5000, purchase_order_items=15000, expenses=3000)


def ids(prefix, n):
    return np.array([f"V2{prefix}{i:05}" for i in range(1, n + 1)])


def generate(folder):
    rng = np.random.default_rng(42)
    fake = Faker("en_IN")
    fake.seed_instance(42)

    def save(name, **columns):
        pd.DataFrame(columns).to_csv(folder / (name + ".csv"), index=False, float_format="%.2f")

    cat, prod, cust, vendor, store = [ids(p, n) for p, n in
        [("C", 20), ("P", 500), ("U", 5000), ("V", 100), ("S", 10)]]
    save("categories", category_id=cat, category_name=[x[0] for x in ITEMS])
    prices = np.array([base + 25 * j for _, _, base in ITEMS for j in range(25)])
    save("products", product_id=prod, category_id=np.repeat(cat, 25),
         product_name=[f"{item} M{j+1:02}" for _, item, _ in ITEMS for j in range(25)],
         price_inr=prices)
    save("customers", customer_id=cust, display_name=[fake.name() for _ in cust])
    save("suppliers", supplier_id=vendor, supplier_name=[fake.company() for _ in vendor])
    save("stores", store_id=store, store_name=CITIES)

    days = pd.date_range("2023-01-01", "2025-12-31")
    # Simulated promotion periods and annual growth.
    weights = np.where(days.month.isin([10, 11]), 1.65, 1.) * (1.12 ** (days.year.to_numpy()-2023))
    weights *= np.where(days.day_of_week >= 5, 1.25, 1.)
    order = ids("O", 50000)
    dates = np.sort(rng.choice(days.to_numpy(), len(order), p=weights/weights.sum()))
    home = rng.choice(store, len(cust), p=np.array([16,15,12,12,11,9,8,7,6,4])/100)
    buyers = rng.choice(len(cust), len(order), p=rng.dirichlet(np.full(len(cust), 2.)))
    shops = home[buyers]
    save("sales_orders", order_id=order, sale_date=dates, customer_id=cust[buyers], store_id=shops)

    # Each pair has six lines split between two orders, from one to five each.
    a = rng.integers(1, 6, len(order)//2)
    sizes = np.column_stack([a, 6-a]).ravel()
    parent = np.repeat(np.arange(len(order)), sizes)
    line = np.arange(len(parent)) - np.repeat(sizes.cumsum()-sizes, sizes) + 1
    # Draw distinct products per basket, with a seasonal boost for bedding.
    choices = rng.integers(0, len(prod), len(parent))
    winter = pd.DatetimeIndex(dates[parent]).month.isin([12, 1])
    boost = winter & (rng.random(len(parent)) < .18)
    choices[boost] = rng.integers(150, 175, boost.sum())
    for offset in range(1, 5):
        mask = line == offset + 1
        idx = np.flatnonzero(mask)
        while len(idx):
            idx = idx[(choices[idx,None] == choices[idx[:,None]-np.arange(1,offset+1)]).any(axis=1)]
            choices[idx] = rng.integers(0, 500, len(idx))
    qty = rng.choice([1,2,3,4], len(parent), p=[.70,.20,.08,.02])
    save("sales_lines", order_id=order[parent], line_id=line, product_id=prod[choices],
         quantity=qty, unit_price_inr=prices[choices])

    po = ids("B", 5000)
    ordered = np.sort(rng.choice(days[:-32].to_numpy(), len(po)))
    suppliers = rng.integers(0,100,len(po))
    due = ordered + np.timedelta64(10, "D")
    lag = rng.integers(-3, 3, len(po)) + np.where(suppliers < 10, 8, 0)
    save("purchase_orders", po_id=po, supplier_id=vendor[suppliers],
         store_id=rng.choice(store,len(po)), ordered_on=ordered, due_on=due,
         received_on=due + lag.astype("timedelta64[D]"))
    sku = (suppliers[:,None] * 5 + np.argsort(rng.random((5000,5)),axis=1)[:,:3]).ravel()
    save("purchase_order_items", po_id=np.repeat(po,3), line_id=np.tile([1,2,3],5000),
         product_id=prod[sku], quantity=rng.integers(5,26,len(sku)),
         unit_cost_inr=prices[sku]*np.where(sku%7==0,.95,.67))
    save("inventory", store_id=np.repeat(store,500), product_id=np.tile(prod,10),
         on_hand=rng.integers(0,41,5000), as_of="2025-12-31T23:59:59+05:30")
    kinds = rng.integers(0,4,3000)
    amounts = np.array([5000,2000,850,1200])[kinds]*rng.integers(1,5,3000)
    amounts[::300] *= 8
    save("expenses", expense_id=ids("E",3000), store_id=rng.choice(store,3000),
         incurred_on=rng.choice(days.to_numpy(),3000),
         expense_type=np.array(["Maintenance","Transport","Supplies","Utilities"])[kinds],
         amount_inr=amounts)


def verify(folder):
    tables = {}
    for name, count in COUNTS.items():
        frame = pd.read_csv(folder / (name + ".csv"), dtype=str)
        keys = list(frame.columns[:2 if name in ("inventory","sales_lines","purchase_order_items") else 1])
        if len(frame) != count or frame.isna().any().any() or frame.duplicated(keys).any():
            raise ValueError(f"Check count, missing values or duplicate keys in {name}")
        tables[name] = frame
    for name in ("categories","products","customers","stores","suppliers","sales_orders","purchase_orders"):
        master = tables[name]
        key = master.columns[0]
        for child, frame in tables.items():
            if key in frame and not frame[key].isin(master[key]).all():
                raise ValueError(f"Broken {key} in {child}")
    for name, frame in tables.items():
        for col in frame:
            if col.endswith("_inr") or col in ("quantity","on_hand"):
                values = pd.to_numeric(frame[col])
                if (values < 0).any() or (col == "quantity" and (values == 0).any()):
                    raise ValueError(f"Invalid {name}.{col}")
    po = tables["purchase_orders"]
    for col in ("due_on","received_on"):
        if (pd.to_datetime(po[col]) < pd.to_datetime(po.ordered_on)).any():
            raise ValueError("Invalid purchase dates")
    lines = tables["sales_lines"]
    if lines.order_id.nunique()!=50000 or lines.duplicated(["order_id","product_id"]).any():
        raise ValueError("Check baskets")
    sales = lines.merge(tables["sales_orders"], on="order_id", validate="many_to_one")
    months = pd.to_datetime(sales.sale_date).dt.to_period("M")
    if set(months) != set(pd.period_range("2023-01","2025-12",freq="M")):
        raise ValueError("Check sales dates")
    sales["gross"] = sales.quantity.astype(int) * sales.unit_price_inr.map(Decimal)
    print("PASS:", len(tables), "files,", sum(COUNTS.values()), "records, 36 months")
    print(sales.groupby(months.dt.year).gross.sum())
    print("Gross INR", sales.gross.sum(), "Late POs", (po.received_on>po.due_on).sum(),
          "Zero stock", (tables["inventory"].on_hand=="0").sum())


if __name__ == "__main__":
    if OUT.exists():
        verify(OUT)
    else:
        with TemporaryDirectory(dir=OUT.parent) as temp:
            staging = Path(temp) / "generated"
            staging.mkdir()
            generate(staging)
            verify(staging)
            staging.rename(OUT)

