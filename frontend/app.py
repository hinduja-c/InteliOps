"""Local sales overview. All business data comes from the FastAPI service."""
from pathlib import Path

import altair as alt
import httpx
import pandas as pd
import streamlit as st

st.set_page_config(page_title="IntelliOps | Sales", layout="wide")
st.html(Path(__file__).with_name("sales.css"))
st.html("""
<div class="mast">
  <div class="identity"><span class="mark"><i></i><i></i><i></i></span>
  IntelliOps <span class="division">Retail analytics</span></div>
  <span class="sample">Synthetic data &nbsp; · &nbsp; INR</span>
</div>
""")
with st.container(key="period"):
    left, right = st.columns([3, 1], vertical_alignment="center")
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


def sparkline(series, color):
    """Scale each monthly series independently inside its card."""
    lo, hi = series.min(), series.max()
    coords = []
    for i, v in enumerate(series):
        y = 18 if hi == lo else 33 - 29 * (v - lo) / (hi - lo)
        coords.append(f"{i * 240 / max(len(series)-1,1):.2f},{y:.2f}")
    points = " ".join(coords)
    return f"""
    <svg viewBox="0 0 240 38" width="100%" height="38" preserveAspectRatio="none"
         role="img" aria-label="Monthly trend, earliest to latest">
      <polygon points="0,38 {points} 240,38" fill="{color}" opacity=".11"/>
      <polyline fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round"
                vector-effect="non-scaling-stroke" points="{points}"/>
    </svg>"""


left.caption(f"{df.month_start.min():%b %Y} – {df.month_start.max():%b %Y}   ·   {len(df)} months")
cards = st.container(key="kpis").columns(4)
metrics = [
    ("Gross sales", f"₹{float(totals['gross_inr'])/1e7:.2f} Cr", "gross_inr", "payments", "#14b8a6"),
    ("Orders", f"{totals['orders']:,}", "orders", "shopping_bag", "#6495ed"),
    ("Units sold", f"{totals['units']:,}", "units", "inventory_2", "#a78bfa"),
    ("Average order", f"₹{float(totals['avg_order_inr']):,.2f}", "avg_order_inr", "receipt_long", "#e69a43"),
]
for card, (label, value, field, icon, color) in zip(cards, metrics):
    with card.container(border=True):
        st.metric(label, value, icon=f":material/{icon}:", help="Trend shows monthly values for this period.")
        st.markdown(sparkline(df[field], color), unsafe_allow_html=True)

with st.container(border=True, key="performance"):
    title, switch = st.columns([3, 2])
    title.subheader("Monthly performance")
    choice = switch.radio("Measure", ["Sales", "Orders", "Units"], horizontal=True, label_visibility="collapsed")
    col = {"Sales":"gross_inr", "Orders":"orders", "Units":"units"}[choice]
    axis = "Gross sales (INR)" if choice == "Sales" else choice
    peak = df.loc[df[col].idxmax()]
    mean = df[col].mean()
    def formatted(value):
        return f"₹{value/1e5:,.2f} lakh" if choice == "Sales" else f"{value:,.0f}"

    st.html(f"""<div class="insights">
      <span><b class="swatch"></b> Peak · {peak.month_start:%b %Y} <strong>{formatted(peak[col])}</strong></span>
      <span><b class="dash"></b> Monthly average <strong>{formatted(mean)}</strong></span>
    </div>""")
    chart = alt.Chart(df).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
        x=alt.X("month_start:O", timeUnit="yearmonth", title=None,
                axis=alt.Axis(format="%b %y", labelAngle=-45, labelOverlap=True)),
        y=alt.Y(col+":Q", title=axis, axis=alt.Axis(format="~s")),
        color=alt.condition(alt.datum[col] == float(peak[col]), alt.value("#e59139"), alt.value("#149e94")),
        tooltip=[alt.Tooltip("month_start:T", title="Month", format="%b %Y"),
                 alt.Tooltip(col+":Q", title=axis, format=",.0f")])
    reference = alt.Chart(pd.DataFrame({"average":[mean]})).mark_rule(
        color="#94a3b8", strokeDash=[6,4], strokeWidth=1.6
    ).encode(y=alt.Y("average:Q", title=axis))
    st.altair_chart((chart + reference).properties(height=265), width="stretch")

heading, export = st.columns([3, 1], vertical_alignment="center")
heading.subheader("Monthly breakdown")
export.download_button("Download CSV", pd.DataFrame(rows).to_csv(index=False), f"sales-{year.replace(' ','-')}.csv", "text/csv", icon=":material/download:")
df["month_start"] = df.month_start.dt.strftime("%Y-%m")
st.dataframe(df.rename(columns=dict(month_start="Month", gross_inr="Sales (INR)", orders="Orders",
    units="Units", sales_lines="Lines", avg_order_inr="Avg. order (INR)", mom_pct="MoM %",
    yoy_pct="YoY %", ytd_inr="YTD (INR)")), hide_index=True, width="stretch")
st.caption("MoM compares the previous month. YoY compares the same month a year earlier. Blank cells mean no prior comparison.")
