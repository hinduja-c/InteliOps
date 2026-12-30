"""Operational pages for the synthetic retail snapshot."""
import altair as alt
import pandas as pd
import streamlit as st


def pick(frame, column, label):
    options = sorted(frame[column].unique())
    choice = st.selectbox(label, ["All"] + options)
    return frame if choice == "All" else frame[frame[column] == choice]


def details(frame, name):
    st.subheader(f"{name.title()} details")
    st.caption(f"{len(frame):,} matching records · download reflects the current filters")
    st.download_button("Download CSV", frame.to_csv(index=False), f"{name}.csv",
                       "text/csv", icon=":material/download:")
    st.dataframe(frame.rename(columns=lambda c: c.replace("_", " ").title().replace("Inr","INR")),
                 hide_index=True, width="stretch")


def rank(frame, name, value, color="#15998e"):
    values = frame.nlargest(10, value)
    chart = alt.Chart(values).mark_bar(color=color,cornerRadiusEnd=4).encode(
        y=alt.Y(name+":N", sort="-x", title=None,axis=alt.Axis(labelLimit=165,labelOverlap=False)),
        x=alt.X(value+":Q", title={"gross_inr":"Sales (INR)","amount_inr":"Expenses (INR)","on_time_pct":"On time (%)"}.get(value,value.title()),axis=alt.Axis(format="~s")),
        tooltip=[alt.Tooltip(name+":N",title="Group"),alt.Tooltip(value+":Q",format=",.2f" if value=="on_time_pct" else ",.0f",title=value.replace("_"," "))])
    st.altair_chart(chart.properties(height=max(210,len(values)*32)),width="stretch")


def customers(df, cards, money):
    buyers = df.orders.gt(0).sum()
    repeat = df.orders.gt(1).sum()
    cards([("Customers",f"{len(df):,}","Registered"),
           ("Buyers",f"{buyers:,}","At least one order"),
           ("Repeat buyers",f"{repeat:,}",f"{100*repeat/max(1,buyers):.1f}% of buyers"),
           ("Sales per buyer",money(df.gross_inr.sum()/max(1,buyers)),"Period gross sales ÷ buyers")])
    a,b = st.columns(2)
    with a.container(border=True):
        st.subheader("Customer segments")
        rank(df.groupby("segment").size().reset_index(name="customers"),"segment","customers")
    with b.container(border=True):
        st.subheader("Sales by segment")
        rank(df.groupby("segment",as_index=False).gross_inr.sum(),"segment","gross_inr","#668bd6")
    with st.expander("How to read RFM scores and segments"):
        st.write("The three digits score recency, frequency and monetary value from 1 to 5 among buyers. Higher is better. Recency uses 31 December of the final selected year. Customers without orders have no score.")
        st.write("Inactive means over 180 days since purchase. Among the remaining buyers, one-time buyers are separate. Repeat buyers scoring at least 4 on all three measures are Champions. The Repeat segment contains the remaining active repeat buyers. The repeat KPI includes all buyers with multiple orders.")
    rows = pick(df,"segment","Customer segment")
    query = st.text_input("Find a customer by name or ID").strip()
    if query:
        rows = rows[(rows.display_name+" "+rows.customer_id).str.contains(query,case=False,regex=False)]
    details(rows,"customers")


def suppliers(df, cards, money):
    count, late = df.orders.sum(), df.late.sum()
    cards([("Active suppliers",f"{(df.orders>0).sum():,}",f"{len(df)} registered"),
           ("Purchase orders",f"{count:,}","By placement date"),
           ("On time",f"{100*(count-late)/max(1,count):.1f}%","Weighted by orders"),
           ("Late orders",f"{late:,}","Received after due date")])
    minimum = st.slider("Minimum purchase orders per supplier",1,max(2,int(df.orders.max())),1)
    rows = df[df.orders>=minimum].copy()
    rows["supplier"] = rows.supplier_name+" · "+rows.supplier_id
    a,b = st.columns(2)
    with a.container(border=True):
        st.subheader("Most late orders")
        rank(rows,"supplier","late","#e39745")
    with b.container(border=True):
        st.subheader("Highest on-time rates")
        rank(rows,"supplier","on_time_pct")
    st.caption("Ranks and KPIs cover the period. Average delay includes late orders only. The minimum volume filters charts and details.")
    details(rows.drop(columns="supplier"),"suppliers")


def inventory(df, cards, money):
    st.caption(f"Stock on {df.snapshot_date.iloc[0]} · One balance per store and product. Historical balances are unavailable.")
    a,b,c = st.columns(3)
    with a:
        rows = pick(df,"store_name","Store")
    with b:
        rows = pick(rows,"category_name","Category")
    threshold = c.number_input("Low stock up to (units)",min_value=1,value=5,step=1)
    rows = rows.copy()
    rows["status"] = rows.on_hand.map(lambda x: "Out of stock" if not x else "Low" if x<=threshold else "Available")
    cards([("Units on hand",f"{rows.on_hand.sum():,}","Selected locations"),
           ("Products",f"{rows.product_id.nunique():,}",f"{len(rows):,} store–product pairs"),
           ("Out of stock",f"{(rows.on_hand==0).sum():,}","Zero balances"),
           ("Low stock",f"{(rows.status=='Low').sum():,}",f"1–{threshold} units per pair")])
    st.subheader("Stock by store")
    counts = rows.groupby(["store_name","status"]).size().reset_index(name="pairs")
    chart = alt.Chart(counts).mark_bar().encode(
        x=alt.X("pairs:Q",title="Store–product pairs"),y=alt.Y("store_name:N",title=None),
        color=alt.Color("status:N",title=None,scale=alt.Scale(domain=["Available","Low","Out of stock"],
                       range=["#149e94","#e6a047","#d65b60"])),tooltip=["store_name","status","pairs"])
    st.altair_chart(chart.properties(height=max(100,26*rows.store_name.nunique())),width="stretch")
    details(pick(rows,"status","Stock status"),"inventory")


def expenses(df, cards, money):
    st.caption("A flag identifies spending to review. It does not establish an error.")
    rows = pick(df,"store_name","Store")
    flagged = rows[rows.flagged]
    cards([("Expenses",money(rows.amount_inr.sum()),"Recorded operating costs"),
           ("Transactions",f"{len(rows):,}","Selected stores"),
           ("Flagged",str(len(flagged)),"Above category threshold"),
           ("Flagged spend",money(flagged.amount_inr.sum()),"Full flagged amounts")])
    a,b = st.columns(2)
    with a.container(border=True):
        st.subheader("Monthly spending")
        monthly = rows.groupby(rows.incurred_on.str[:7]).amount_inr.sum()
        st.line_chart(monthly,color="#149e94",height=200,x_label="Month",y_label="INR")
    with b.container(border=True):
        st.subheader("Expenses by type")
        rank(rows.groupby("expense_type",as_index=False).amount_inr.sum(),"expense_type","amount_inr","#668bd6")
    st.caption("For each expense type across all stores in the period, the threshold is the 75th percentile plus 1.5 times the interquartile range.")
    rows = pick(rows,"expense_type","Expense type")
    if st.checkbox("Only flagged expenses"):
        rows = rows[rows.flagged]
    details(rows.sort_values("amount_inr",ascending=False),"expenses")


PAGES = {"Customer Analytics": customers, "Supplier Performance": suppliers,
         "Inventory Management": inventory, "Expense Analytics": expenses}

