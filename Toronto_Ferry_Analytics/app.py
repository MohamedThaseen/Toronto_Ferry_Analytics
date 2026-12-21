import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(page_title="Toronto Island Ferry Analytics", layout="wide")

@st.cache_data
def load_data(path="ferry_clean.csv"):
    df = pd.read_csv(path, parse_dates=["timestamp"])
    return df

df = load_data()

st.title("🚢 Toronto Island Ferry — Passenger Flow Analytics")
st.caption("Operations | Policy Planning | Management Dashboard")

# ---------------- Sidebar filters ----------------
st.sidebar.header("Filters")
min_date, max_date = df["timestamp"].min().date(), df["timestamp"].max().date()
date_range = st.sidebar.date_input(
    "Date range", value=(max_date - pd.Timedelta(days=30), max_date),
    min_value=min_date, max_value=max_date,
)
hour_range = st.sidebar.slider("Hour of day", 0, 23, (0, 23))
weekend_filter = st.sidebar.selectbox("Day type", ["All", "Weekday", "Weekend"])
role = st.sidebar.selectbox(
    "Viewing as", ["Operations team", "Policy planner", "Management stakeholder"]
)

if isinstance(date_range, tuple) and len(date_range) == 2:
    start_date, end_date = date_range
else:
    start_date, end_date = min_date, max_date

mask = (
    (df["timestamp"].dt.date >= start_date)
    & (df["timestamp"].dt.date <= end_date)
    & (df["hour"].between(hour_range[0], hour_range[1]))
)
if weekend_filter == "Weekday":
    mask &= ~df["is_weekend"]
elif weekend_filter == "Weekend":
    mask &= df["is_weekend"]

fdf = df.loc[mask].copy()

# ---------------- KPI cards ----------------
total_sales = int(fdf["sales_count"].sum())
total_redemptions = int(fdf["redemption_count"].sum())
net_movement = total_sales - total_redemptions
avg_sales_per_hr = fdf.groupby(fdf["timestamp"].dt.floor("h"))["sales_count"].sum().mean()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Tickets Sold", f"{total_sales:,}")
c2.metric("Tickets Redeemed", f"{total_redemptions:,}")
c3.metric("Net Passenger Movement", f"{net_movement:,}")
c4.metric("Avg Sales / Hour", f"{avg_sales_per_hr:,.1f}" if pd.notna(avg_sales_per_hr) else "n/a")

st.divider()

# ---------------- Time series ----------------
st.subheader("Ticket Activity Over Time")
agg_choice = st.radio("Aggregation", ["15-min (raw)", "Hourly", "Daily"], horizontal=True)

ts = fdf.set_index("timestamp")[["sales_count", "redemption_count"]]
if agg_choice == "Hourly":
    ts = ts.resample("h").sum()
elif agg_choice == "Daily":
    ts = ts.resample("D").sum()
ts["net_movement"] = ts["sales_count"] - ts["redemption_count"]
ts = ts.reset_index()

fig = go.Figure()
fig.add_trace(go.Scatter(x=ts["timestamp"], y=ts["sales_count"], name="Sales"))
fig.add_trace(go.Scatter(x=ts["timestamp"], y=ts["redemption_count"], name="Redemptions"))
fig.update_layout(height=420, xaxis_title="Time", yaxis_title="Tickets")
st.plotly_chart(fig, use_container_width=True)

st.subheader("Net Passenger Movement")
fig2 = px.bar(ts, x="timestamp", y="net_movement", title=None)
fig2.update_layout(height=350, xaxis_title="Time", yaxis_title="Net movement (Sales - Redemptions)")
st.plotly_chart(fig2, use_container_width=True)

st.divider()

# ---------------- Peak vs off-peak ----------------
st.subheader("Peak vs Off-Peak Comparison")
hourly_avg = fdf.groupby("hour")[["sales_count", "redemption_count"]].mean().reset_index()
hourly_avg["total_activity"] = hourly_avg["sales_count"] + hourly_avg["redemption_count"]
threshold = hourly_avg["total_activity"].quantile(0.75)
hourly_avg["period"] = hourly_avg["total_activity"].apply(
    lambda x: "Peak" if x >= threshold else "Off-Peak"
)

col1, col2 = st.columns([2, 1])
with col1:
    fig3 = px.bar(
        hourly_avg, x="hour", y="total_activity", color="period",
        title="Average Total Activity by Hour of Day",
        color_discrete_map={"Peak": "#d62728", "Off-Peak": "#1f77b4"},
    )
    st.plotly_chart(fig3, use_container_width=True)
with col2:
    peak_hours = sorted(hourly_avg.loc[hourly_avg["period"] == "Peak", "hour"].tolist())
    st.markdown("**Peak hours identified:**")
    st.write(", ".join(f"{h}:00" for h in peak_hours))

st.divider()
st.caption(
    "Role-based view: "
    + {
        "Operations team": "focus on peak windows above for staffing/scheduling decisions.",
        "Policy planner": "use seasonal and weekday/weekend patterns to inform service-level policy.",
        "Management stakeholder": "refer to the KPI cards above for a high-level operational summary.",
    }[role]
)
