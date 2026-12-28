"""Local sales overview. All business data comes from the FastAPI service."""
import altair as alt
import httpx
import pandas as pd
import streamlit as st

st.set_page_config(page_title="IntelliOps | Sales", layout="wide")
st.markdown("""
<style>
.block-container {padding-top:5.5rem;max-width:1400px}
[data-testid="stMetricValue"] {font-variant-numeric:tabular-nums;font-weight:650;font-size:clamp(1.35rem,2.3vw,2rem)}
.st-key-kpis [data-testid="stHorizontalBlock"] {
    display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:1rem;
}
.st-key-kpis [data-testid="stColumn"] {min-width:0;width:100%}
@media (max-width:1050px) {
    .st-key-kpis [data-testid="stHorizontalBlock"] {grid-template-columns:repeat(2,minmax(0,1fr))}
}
@media (max-width:480px) {
    .st-key-kpis [data-testid="stHorizontalBlock"] {grid-template-columns:1fr}
}
.brand {font-size:.8rem;font-weight:750;letter-spacing:.14em;color:#12887b}
</style>
<div class="brand">INTELLIOPS &nbsp; / &nbsp; RETAIL ANALYTICS</div>
""", unsafe_allow_html=True)
left, right = st.columns([3, 1])
left.title("Sales overview")
year = right.selectbox("Reporting period", ["All years", "2025", "2024", "2023"])
params = {} if year == "All years" else {"year": year}
try:
    with httpx.Client(base_url="http://127.0.0.1:8000/api/v1/sales/", timeout=12, trust_env=False) as client:
        totals = client.get("summary", params=params).raise_for_status().json()
        rows = client.get("monthly", params=params).raise_for_status().json()
except httpx.HTTPError:
    st.error("Sales data unavailable. Check the backend terminal and http://127.0.0.1:8000/health.")
    st.button("Retry")
    st.stop()
if not rows:
    st.info("No sales for this period.")
    st.stop()

df = pd.DataFrame(rows)
df["month_start"] = pd.to_datetime(df.month_start)
for col in ["gross_inr", "avg_order_inr", "mom_pct", "yoy_pct", "ytd_inr"]:
    df[col] = pd.to_numeric(df[col])
st.caption(f"{df.month_start.min():%b %Y} – {df.month_start.max():%b %Y}   ·   Synthetic retail data   ·   INR")
cards = st.container(key="kpis").columns(4)
for card, label, value in zip(cards, ["Gross sales", "Orders", "Units sold", "Average order"],
    [f"₹{float(totals['gross_inr'])/1e7:.2f} Cr", f"{totals['orders']:,}",
     f"{totals['units']:,}", f"₹{float(totals['avg_order_inr']):,.2f}"]):
    card.metric(label, value, border=True)

with st.container(border=True):
    title, switch = st.columns([3, 2])
    title.subheader("Monthly performance")
    choice = switch.radio("Measure", ["Sales", "Orders", "Units"], horizontal=True, label_visibility="collapsed")
    col = {"Sales":"gross_inr", "Orders":"orders", "Units":"units"}[choice]
    axis = "Gross sales (INR)" if choice == "Sales" else choice
    peak = df.loc[df[col].idxmax()]
    st.caption(f"Peak month   ·   {peak.month_start:%B %Y}   ·   {peak[col]:,.0f} {choice.lower() if choice != 'Sales' else 'INR'}")
    chart = alt.Chart(df).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
        x=alt.X("month_start:O", timeUnit="yearmonth", title=None,
                axis=alt.Axis(format="%b %y", labelAngle=-45, labelOverlap=True)),
        y=alt.Y(col+":Q", title=axis, axis=alt.Axis(format="~s")),
        color=alt.condition(alt.datum[col] == float(peak[col]), alt.value("#e59139"), alt.value("#13877e")),
        tooltip=[alt.Tooltip("month_start:T", title="Month", format="%b %Y"),
                 alt.Tooltip(col+":Q", title=axis, format=",.0f")])
    st.altair_chart(chart.properties(height=290), width="stretch")

heading, export = st.columns([4, 1])
heading.subheader("Monthly breakdown")
export.download_button("Download CSV", pd.DataFrame(rows).to_csv(index=False), f"sales-{year.replace(' ','-')}.csv", "text/csv")
df["month_start"] = df.month_start.dt.strftime("%Y-%m")
st.dataframe(df.rename(columns=dict(month_start="Month", gross_inr="Sales (INR)", orders="Orders",
    units="Units", sales_lines="Lines", avg_order_inr="Avg. order (INR)", mom_pct="MoM %",
    yoy_pct="YoY %", ytd_inr="YTD (INR)")), hide_index=True, width="stretch")
st.caption("MoM compares the previous month. YoY compares the same month a year earlier. Blank cells mean no prior comparison.")
