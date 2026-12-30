"""IntelliOps retail workspace. Business data comes from the local API."""
from io import BytesIO
from pathlib import Path
import altair as alt
import httpx
import pandas as pd
import streamlit as st
from operations import PAGES

st.set_page_config(page_title="IntelliOps | Retail", layout="wide")
st.html(Path(__file__).with_name("sales.css"))
with st.sidebar:
    st.html("""
    <div class="identity"><span class="mark"><i></i><i></i><i></i></span>
    IntelliOps</div>""")
    st.caption("RETAIL ANALYTICS")
    page = st.radio("Workspace", ["Executive Overview", "Sales Analytics", "Product Analytics", *PAGES],
                    key="navigation", label_visibility="collapsed")
    st.divider()
    year = st.selectbox("Reporting period", ["All years", "2025", "2024", "2023"], key="period", disabled=page=="Inventory Management")
    st.caption("Synthetic data · INR · 2023–2025")
    st.link_button("API documentation ↗", "http://127.0.0.1:8000/docs")

period_label = "Dec 2025 snapshot" if page == "Inventory Management" else ("2023 - 2025" if year == "All years" else year)
st.html('<div class="mast"><span class="section-label">INTELLIOPS &nbsp; / &nbsp; RETAIL</span>'
        f'<span class="sample">{period_label} · INR</span></div>')
st.title(page)
params = {} if year == "All years" else {"year": year}


def fetch(endpoint):
    try:
        with httpx.Client(base_url="http://127.0.0.1:8000/api/v1/", timeout=15, trust_env=False) as client:
            return client.get(endpoint, params={} if endpoint=="inventory" else params).raise_for_status().json()
    except httpx.HTTPError as exc:
        if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code == 404:
            st.warning("Restart the FastAPI terminal to load the new pages. Sales Analytics is still available.")
        else:
            st.error("Cannot reach the retail data. Check the FastAPI terminal and /health.")
        st.code(r".\.venv\Scripts\python.exe -m backend.main", language="powershell")
        st.button("Retry")
        st.stop()


def money(n):
    return f"₹{n/1e7:,.2f} Cr" if n >= 1e7 else f"₹{n/1e5:,.2f} L" if n >= 1e5 else f"₹{n:,.0f}"


def cards(items):
    for col, (label, value, detail) in zip(st.container(key="kpis").columns(4), items):
        with col.container(border=True):
            st.metric(label, value)
            st.caption(detail)


def bars(frame, name, field="gross_inr", color="#15998e", ascending=False):
    ordered = frame.sort_values(field, ascending=ascending, kind="stable")
    chart = alt.Chart(ordered).mark_bar(cornerRadiusEnd=4, color=color).encode(
        y=alt.Y(name+":N", sort=ordered[name].tolist(), title=None, axis=alt.Axis(labelLimit=155)),
        x=alt.X(field+":Q", title="Units" if field=="units" else "Sales (INR)", axis=alt.Axis(format="~s")),
        tooltip=[alt.Tooltip(name+":N", title="Name"),
                 alt.Tooltip(field+":Q", title="Units" if field=="units" else "INR", format=",.0f")])
    st.altair_chart(chart.properties(height=max(150,len(frame)*26)), width="stretch")


def overview(products):
    info = fetch("overview")
    months = pd.DataFrame(info["months"])
    sales, expenses, orders = months.sales.sum(), months.expenses.sum(), months.orders.sum()
    growth = info["yoy"]
    note = (f"{info['latest_year']} vs prior year · {growth:+.2f}%" if growth is not None
            else "Prior year unavailable")
    cards([("Gross sales", money(sales), note),
           ("Orders", f"{orders:,}", f"₹{sales/orders:,.2f} average order"),
           ("Buying customers", f"{info['buyers']:,}", f"{info['customers']:,} registered"),
           ("Expenses", money(expenses), "Recorded operating costs")])
    trend, notices = st.columns([2,1])
    with trend.container(border=True):
        st.subheader("Sales and expenses")
        series = months.melt("month_start", ["sales","expenses"], "Measure","INR")
        series["Measure"] = series.Measure.str.title()
        chart = alt.Chart(series).mark_line(point=True).encode(
            x=alt.X("month_start:T",title=None,axis=alt.Axis(format="%b %y",tickCount=6)),
            y=alt.Y("INR:Q",title=None,axis=alt.Axis(format="~s")),
            color=alt.Color("Measure:N",scale=alt.Scale(domain=["Sales","Expenses"],range=["#14aa9c","#e89e46"]),
                            legend=alt.Legend(orient="top",title=None)),
            tooltip=[alt.Tooltip("month_start:T",title="Month",format="%b %Y"),"Measure",alt.Tooltip("INR:Q",format=",.0f")])
        st.altair_chart(chart.properties(height=200),width="stretch")
    with notices.container(border=True):
        st.subheader("Needs attention")
        late = 100*info["late"]/info["purchases"] if info["purchases"] else None
        st.metric("Late deliveries", f"{late:.1f}%" if late is not None else "—")
        st.caption(f"{info['late']:,} of {info['purchases']:,} purchase orders placed in period")
        st.divider()
        st.metric("Out of stock", f"{info['stockouts']:,}")
        st.caption(f"Store–product pairs · fixed snapshot {info['stock_date']}")
    a,b = st.columns(2)
    with a.container(border=True):
        st.subheader("Top 5 products by sales")
        bars(products.head(), "product_name")
    with b.container(border=True):
        st.subheader("Top 5 stores by sales")
        bars(pd.DataFrame(info["top_stores"]), "store_name", color="#658ad5")


def catalogue(products):
    cat, sort, edge = st.columns([2,1,1])
    category = cat.selectbox("Category", ["All categories"]+sorted(products.category_name.unique()))
    measure = sort.selectbox("Rank by", ["Gross sales","Units sold"])
    ascending = edge.selectbox("Show",["Top 10","Bottom 10"]) == "Bottom 10"
    field = "units" if measure=="Units sold" else "gross_inr"
    frame = products if category=="All categories" else products[products.category_name==category]
    frame = frame.sort_values([field,"product_id"],ascending=[ascending,True])
    total = frame.gross_inr.sum()
    cards([("Products",f"{len(frame):,}",f"{frame.category_name.nunique()} categories"),
           ("Gross sales",money(total),"Selected products"),
           ("Units sold",f"{frame.units.sum():,}","Selected products"),
           ("Revenue share",f"{100*total/products.gross_inr.sum():.2f}%","Of all product sales")])
    a,b = st.columns(2)
    with a.container(border=True):
        st.subheader(("Bottom" if ascending else "Top")+" products")
        bars(frame.head(10),"product_name",field,ascending=ascending)
    with b.container(border=True):
        st.subheader("Category comparison")
        st.caption("All categories · "+measure.lower())
        grouped = products.groupby("category_name",as_index=False)[field].sum()
        bars(grouped.nlargest(10,field),"category_name",field,"#658ad5")
    st.subheader("Product details")
    st.caption("The table and downloads include all products in the selected category. Share uses total sales for the reporting period.")
    report = frame.rename(columns={"product_id":"ID","product_name":"Product","category_name":"Category",
        "gross_inr":"Sales (INR)","units":"Units","share_pct":"Share (%)"})
    st.dataframe(report,hide_index=True,width="stretch")
    file = BytesIO()
    with pd.ExcelWriter(file,engine="xlsxwriter",engine_kwargs={"options":{"strings_to_formulas":False,"strings_to_urls":False}}) as writer:
        report.to_excel(writer,index=False,sheet_name="Products")
        tab = writer.sheets["Products"]
        tab.freeze_panes(1,0)
        tab.autofilter(0,0,len(report),len(report.columns)-1)
        tab.set_column(0,5,20)
        tab.set_column(1,1,30)
    with st.container(horizontal=True):
        st.download_button("Excel workbook",file.getvalue(),"products.xlsx",mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        st.download_button("CSV file",report.to_csv(index=False),"products.csv",mime="text/csv")


if page in PAGES:
    render = PAGES[page]
    render(pd.DataFrame(fetch(render.__name__)), cards, money)
elif page == "Sales Analytics":
    from sales import render_sales
    render_sales(fetch, year)
else:
    data = pd.DataFrame(fetch("products"))
    if page == "Executive Overview":
        overview(data)
    else:
        catalogue(data)
