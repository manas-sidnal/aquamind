import streamlit as st
import pandas as pd
from google.cloud import bigquery
import plotly.express as px
import requests
from datetime import date
from google import genai

st.markdown("""
<style>
div[data-testid="stButton"] {
    display: flex;
    justify-content: flex-end;
}
</style>
""", unsafe_allow_html=True)

@st.cache_data(ttl=3600)
def get_live_rainfall_forecast():
    try:
        url = "https://api.open-meteo.com/v1/forecast"
        params = {
            "latitude": 12.9716, "longitude": 77.5946,
            "daily": "precipitation_sum", "timezone": "Asia/Kolkata", "forecast_days": 3
        }
        resp = requests.get(url, params=params, timeout=5).json()
        total = sum(resp["daily"]["precipitation_sum"])
        return round(total, 1), True
    except Exception:
        return None, False

live_rain, live_ok = get_live_rainfall_forecast()

st.set_page_config(page_title="AquaMind — Bangalore Water Decision Intelligence", layout="wide")

PROJECT_ID = "aquamind-blr"
DATASET = "aquamind_blr"

@st.cache_resource
def get_client():
    return bigquery.Client(project=PROJECT_ID)

@st.cache_resource
def get_genai_client():
    return genai.Client(vertexai=True, project=PROJECT_ID, location="us-central1")

def explain_decision(row):
    client = get_genai_client()
    prompt = f"""You are AquaMind, a water security assistant for Bangalore apartment managers.
Explain this building's water situation in 3-4 plain-English sentences, in a helpful, direct tone.

Building: {row['building_id']} in {row['ward']}, {row['num_flats']} flats
Decision: {row['decision']}
Days until sump empty: {row['days_until_empty']:.1f}
Consumption trend: {row['consumption_trend_pct']:.0f}% vs 30-day average
3-day rain forecast: {row['forecast_next3d_rain_mm']:.0f}mm

Explain why this decision was made and what the manager should do."""

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt
    )
    return response.text

@st.cache_data(ttl=600)
def load_snapshot():
    client = get_client()
    query = f"""
        SELECT building_id, ward, num_flats, days_until_empty,
               tanker_trucks_ordered, decision, forecast_next3d_rain_mm,
               consumption_trend_pct
        FROM `{PROJECT_ID}.{DATASET}.demo_snapshot`
    """
    return client.query(query).to_dataframe()

df = load_snapshot()

DECISION_COLORS = {
    "BOOK TANKER TODAY": "#DC2626",
    "MONITOR CLOSELY": "#D97706",
    "WAIT": "#0891B2",
    "NO ACTION NEEDED": "#16A34A",
}

st.markdown("""
    <h1 style='margin-bottom:0;'>💧 AquaMind</h1>
    <p style='color:#475569; margin-top:0; font-size:18px;'>
    Bangalore Water Decision Intelligence — turning fragmented sump, borewell, and rainfall data into daily tanker booking decisions
    </p>
""", unsafe_allow_html=True)

if live_ok:
    st.success(f"🌧️ Live 3-day rainfall forecast for Bangalore (fetched now via Open-Meteo): **{live_rain}mm**")
else:
    st.warning("Live forecast unavailable, showing historical data only.")

st.divider()

# ---- KPI ROW ----
col1, col2, col3, col4 = st.columns(4)
col1.metric("Buildings Monitored", f"{len(df):,}")
col2.metric("Tankers Needed Today", int(df[df['decision']=='BOOK TANKER TODAY']['tanker_trucks_ordered'].sum()))
col3.metric("Est. Cost Today (₹)", f"{int(df[df['decision']=='BOOK TANKER TODAY']['tanker_trucks_ordered'].sum() * 1800):,}")
col4.metric("Avg Days-to-Empty", f"{df['days_until_empty'].mean():.1f}")

st.divider()

st.subheader("Why Proactive Booking Matters")
REACTIVE_SURGE_MULTIPLIER = 1.35  # panic-booked tankers during acute shortage typically cost 25-45% more (market rate surge)

proactive_cost = int(df[df['decision'].isin(['BOOK TANKER TODAY', 'MONITOR CLOSELY'])]['tanker_trucks_ordered'].sum() * 1800)
reactive_cost = int(proactive_cost * REACTIVE_SURGE_MULTIPLIER)
savings = reactive_cost - proactive_cost

c1, c2, c3 = st.columns(3)
c1.metric("Cost if booked proactively (today)", f"₹{proactive_cost:,}")
c2.metric("Cost if booked reactively (panic, post-shortage)", f"₹{reactive_cost:,}", delta=f"+₹{savings:,}", delta_color="inverse")
c3.metric("Estimated savings across monitored buildings", f"₹{savings:,}")

st.caption("Reactive/panic bookings during acute shortage typically carry a 25-45% price surge due to demand spikes and limited tanker availability — proactive booking avoids this.")

st.divider()
# ---- SIDEBAR FILTER ----
st.sidebar.header("Filters")
ward_filter = st.sidebar.multiselect("Ward", options=sorted(df["ward"].unique()), default=sorted(df["ward"].unique()))
decision_filter = st.sidebar.multiselect("Decision", options=list(DECISION_COLORS.keys()), default=list(DECISION_COLORS.keys()))

filtered = df[df["ward"].isin(ward_filter) & df["decision"].isin(decision_filter)]

# ---- WARD CHART ----
c1, c2 = st.columns([2, 1])
with c1:
    st.subheader("Tanker Bookings by Ward")
    chart_data = df[df["decision"] == "BOOK TANKER TODAY"].groupby("ward").size().reset_index(name="count")
    fig = px.bar(chart_data, x="ward", y="count", color="ward",
                 color_discrete_sequence=px.colors.sequential.Teal_r)
    fig.update_layout(showlegend=False, plot_bgcolor="white")
    st.plotly_chart(fig, use_container_width=True)

with c2:
    st.subheader("Decision Breakdown")
    dist = df["decision"].value_counts().reset_index()
    dist.columns = ["decision", "count"]
    fig2 = px.pie(dist, names="decision", values="count",
                  color="decision", color_discrete_map=DECISION_COLORS, hole=0.4)
    st.plotly_chart(fig2, use_container_width=True)

st.divider()

# ---- DECISION CARDS ----
st.subheader("Buildings Requiring Attention")

urgent_all = filtered[filtered["decision"].isin(["BOOK TANKER TODAY", "MONITOR CLOSELY"])].copy()
zero_cases = urgent_all[urgent_all["days_until_empty"] <= 0.05]
graduated_cases = urgent_all[urgent_all["days_until_empty"] > 0.05].sort_values("days_until_empty")
urgent = pd.concat([graduated_cases, zero_cases]).reset_index(drop=True)

if len(urgent) == 0:
    st.info("No urgent buildings match the current filter.")
else:
    for _, row in urgent.head(15).iterrows():
        color = DECISION_COLORS[row["decision"]]
        due_val = row["days_until_empty"]
        due_display = "SUMP ALREADY EMPTY" if due_val <= 0.05 else f"{due_val:.1f} days remaining"
        due_label_color = "#991B1B" if due_val <= 0.05 else "#475569"

        st.markdown(f"""
        <div style='border-left: 6px solid {color}; background:#FFFFFF; padding:12px 16px;
                    border-radius:8px; margin-bottom:10px; box-shadow:0 1px 3px rgba(0,0,0,0.08);'>
            <div style='display:flex; justify-content:space-between; align-items:center;'>
                <div>
                    <b style='font-size:16px;'>{row['building_id']}</b> — {row['ward']} ({row['num_flats']} flats)
                </div>
                <div style='background:{color}; color:white; padding:4px 12px; border-radius:20px; font-weight:600; font-size:12px; letter-spacing:0.3px;'>
                    {row['decision']}
                </div>
            </div>
            <div style='margin-top:6px; color:{due_label_color}; font-size:14px; font-weight:{"700" if due_val <= 0.05 else "400"};'>
                {due_display} &nbsp;|&nbsp;
                <span style='color:#475569; font-weight:400;'>
                Consumption trend: <b>{row['consumption_trend_pct']:.0f}%</b> vs 30-day avg &nbsp;|&nbsp;
                Rain forecast (3d): <b>{row['forecast_next3d_rain_mm']:.0f}mm</b>
                </span>
            </div>
        </div>
        """, unsafe_allow_html=True)
        if st.button("🤖 Ask AquaMind why", key=f"explain_{row['building_id']}"):
            with st.spinner("Thinking..."):
                explanation = explain_decision(row)
            st.info(explanation)

st.divider()
st.subheader("Building Trend — 30-Day History")

selected_building = st.selectbox("Select a building to inspect", options=sorted(filtered["building_id"].unique()) if len(filtered) > 0 else [])

if selected_building:
    @st.cache_data(ttl=600)
    def load_building_history(building_id):
        client = get_client()
        query = f"""
            SELECT TIMESTAMP_SECONDS(CAST(date/1000000000 AS INT64)) as date,
                   sump_level_liters, sump_capacity_liters, tanker_trucks_ordered,
                   consumption_liters, borewell_yield_lpm
            FROM `{PROJECT_ID}.{DATASET}.building_features`
            WHERE building_id = '{building_id}'
              AND TIMESTAMP_SECONDS(CAST(date/1000000000 AS INT64))
                  BETWEEN TIMESTAMP('2025-03-18') AND TIMESTAMP('2025-04-17')
            ORDER BY date
        """
        return client.query(query).to_dataframe()

    hist = load_building_history(selected_building)

    if len(hist) > 0:
        hist["sump_pct"] = (hist["sump_level_liters"] / hist["sump_capacity_liters"] * 100).round(1)

        fig3 = px.line(hist, x="date", y="sump_pct", markers=True,
                        labels={"sump_pct": "Sump Level (%)", "date": "Date"})
        fig3.update_traces(line_color="#0891B2", line_width=3)

        tanker_days = hist[hist["tanker_trucks_ordered"] > 0]
        if len(tanker_days) > 0:
            fig3.add_scatter(x=tanker_days["date"], y=tanker_days["sump_pct"],
                              mode="markers", marker=dict(color="#DC2626", size=12, symbol="triangle-up"),
                              name="Tanker Booked")

        fig3.update_layout(plot_bgcolor="white", height=350, showlegend=True)
        st.plotly_chart(fig3, use_container_width=True)
        st.caption(f"Red triangles mark days a tanker was booked for {selected_building}. This is why the current recommendation was made — not a guess, a trend.")
    else:
        st.info("No history found for this building.")

with st.expander("Full building data table"):
    st.dataframe(filtered, use_container_width=True)

st.caption("Data: Real historical rainfall (Open-Meteo) + synthetic building-level operations calibrated to real Bangalore ward-level groundwater/borewell statistics (OpenCity, CGWB, Citizen Matters water security index).")