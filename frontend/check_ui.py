from streamlit.testing.v1 import AppTest

app = AppTest.from_file("app.py", default_timeout=40).run()
assert not app.exception and not app.error, (app.exception,app.error)
assert app.metric[1].value=="50,000" and len(app.dataframe[0].value)==36
app.selectbox[0].select("2025").run()
assert len(app.dataframe[0].value)==12 and app.metric[0].value.endswith("10.94 Cr")
app.radio[0].set_value("Orders").run()
assert not app.exception and not app.error
print("PASS: 36 months, 50,000 orders, 2025 filter and orders chart")

