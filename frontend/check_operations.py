"""Integration checks for the original retail snapshot and the running API."""
import httpx
from streamlit.testing.v1 import AppTest


def check():
    with httpx.Client(base_url="http://127.0.0.1:8000/api/v1/",timeout=30,trust_env=False) as client:
        for period in ["","?year=2025","?year=2024","?year=2023"]:
            def get(path):
                return client.get(path+period).raise_for_status().json()
            overview = get("overview")
            customers = get("customers")
            assert len(customers)==5000 and sum(r["orders"]>0 for r in customers)==overview["buyers"]
            assert sum(r["gross_inr"] for r in customers)==sum(m["sales"] for m in overview["months"])
            assert all(r["rfm"] is None or (len(r["rfm"])==3 and set(r["rfm"])<=set("12345")) for r in customers)
            suppliers = get("suppliers")
            assert len(suppliers)==100 and sum(r["late"] for r in suppliers)==overview["late"]
            expenses = get("expenses")
            assert sum(r["amount_inr"] for r in expenses)==sum(m["expenses"] for m in overview["months"])
            print(period,overview["buyers"],overview["late"],sum(r["flagged"] for r in expenses),flush=True)
        stock = client.get("inventory").raise_for_status().json()
        assert len(stock)==5000 and sum(r["on_hand"]==0 for r in stock)==113

    app = AppTest.from_file("app.py",default_timeout=50).run()
    for name,size in [("Customer Analytics",5000),("Supplier Performance",100),
                      ("Inventory Management",5000),("Expense Analytics",3000)]:
        app.radio(key="navigation").set_value(name).run()
        assert not app.exception and not app.error, app.exception
        assert len(app.dataframe[0].value)==size
        if name=="Customer Analytics":
            next(w for w in app.selectbox if w.label=="Customer segment").select("No purchase").run()
            assert len(app.dataframe[0].value)==125
        elif name=="Inventory Management":
            next(w for w in app.selectbox if w.label=="Stock status").select("Out of stock").run()
            assert len(app.dataframe[0].value)==113
        elif name=="Supplier Performance":
            app.slider[0].set_value(50).run()
            assert app.dataframe[0].value.Orders.min()>=50
        else:
            app.checkbox[0].check().run()
            assert app.dataframe[0].value.Flagged.all()
        print("PASS",name,flush=True)


if __name__=="__main__":
    check()
