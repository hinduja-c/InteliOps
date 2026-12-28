from streamlit.testing.v1 import AppTest


def check():
    app = AppTest.from_file("app.py", default_timeout=45).run()
    assert not app.exception and not app.error, (app.exception, app.error)
    assert app.metric[1].value == "50,000"
    app.selectbox[0].select("2025").run()
    assert app.metric[1].value == "18,650"
    app.radio(key="navigation").set_value("Sales Analytics").run()
    assert len(app.dataframe[0].value)==12 and app.metric[0].value.endswith("10.94 Cr")
    next(w for w in app.radio if w.label=="Measure").set_value("Orders").run()
    assert not app.exception and not app.error
    app.radio(key="navigation").set_value("Product Analytics").run()
    assert len(app.dataframe[0].value) == 500
    next(w for w in app.selectbox if w.label=="Category").select("Audio").run()
    next(w for w in app.selectbox if w.label=="Show").select("Bottom 10").run()
    frame = app.dataframe[0].value
    assert len(frame)==25 and frame["Sales (INR)"].is_monotonic_increasing
    assert not app.exception and not app.error
    print("PASS: overview, year, sales, products, category and ranking")


if __name__ == "__main__":
    check()

