import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import json
from datetime import datetime, date, timedelta
from sqlalchemy import create_engine, text
import asyncio
import websockets
import threading
import time
import random

st.set_page_config(page_title="Outbreak Shield AI Dashboard", page_icon="🛡️", layout="wide")

# Load CSS
def load_css(file_name):
    try:
        with open(file_name) as f:
            st.markdown(f'<style>{f.read()}</style>', unsafe_allow_html=True)
    except FileNotFoundError:
        pass
load_css("dashboard/style.css")

# WebSocket listener
WS_URL = "ws://127.0.0.1:8000/ws"
async def ws_listener():
    while True:
        try:
            async with websockets.connect(WS_URL) as ws:
                while True:
                    st.session_state.ws_message_queue.append(await ws.recv())
        except Exception:
            await asyncio.sleep(3)

def run_ws_listener_in_thread():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(ws_listener())

# Init state
if 'ws_thread_started' not in st.session_state:
    st.session_state.ws_message_queue = []
    st.session_state.active_outbreaks = {}
    st.session_state.care_gaps = []
    threading.Thread(target=run_ws_listener_in_thread, daemon=True).start()
    st.session_state.ws_thread_started = True

# DB
engine = create_engine("sqlite:///infection_analytics.db")

FACILITIES = [
    {"id":"nh_ca_la_01","name":"Sunrise Care LA","state":"CA","city":"Los Angeles","lat":34.05,"lon":-118.24},
    {"id":"nh_ca_sd_01","name":"Harbor Rest SD","state":"CA","city":"San Diego","lat":32.72,"lon":-117.16},
    {"id":"nh_ny_nyc_01","name":"Hudson Oaks NYC","state":"NY","city":"New York","lat":40.71,"lon":-74.00},
    {"id":"nh_tx_hou_01","name":"Bayou Senior Houston","state":"TX","city":"Houston","lat":29.76,"lon":-95.37},
    {"id":"nh_fl_mia_01","name":"Atlantic Grove Miami","state":"FL","city":"Miami","lat":25.76,"lon":-80.19},
    {"id":"nh_tx_dal_01","name":"Prairie View Dallas","state":"TX","city":"Dallas","lat":32.78,"lon":-96.80},
    {"id":"nh_ca_sj_01","name":"Silicon Hills SJ","state":"CA","city":"San Jose","lat":37.34,"lon":-121.89},
]
INFECTIONS = [
    ("80382-9", "Influenza A"),
    ("40982-1", "RSV"),
    ("82272-8", "Norovirus"),
    ("18743-5", "C. diff"),
    ("18919-1", "MRSA"),
]

CARE_GAP_TEMPLATES = [
    ("Antiviral not ordered within 24h", "Order Oseltamivir 75mg BID"),
    ("Isolation precautions missing", "Activate Droplet Precautions"),
    ("Follow-up lab not scheduled", "Schedule PCR re-test in 48h"),
    ("Contact precautions delayed", "Initiate Contact Precautions immediately"),
]

def seed_demo_events(target_n=1000):
    """Seed ~target_n rows of mixed infection events across facilities if empty."""
    try:
        with engine.connect() as conn:
            count = conn.execute(text("SELECT COUNT(*) FROM infection_events"))
            total = list(count)[0][0] if count is not None else 0
            if total < target_n:
                now = datetime.utcnow()
                rows = []
                for _ in range(target_n):
                    facility = random.choice(FACILITIES)
                    code, name = random.choice(INFECTIONS)
                    ts = now - timedelta(days=random.randint(0, 60), hours=random.randint(0,23), minutes=random.randint(0,59))
                    rows.append({
                        "facility_id": facility["id"],
                        "patient_id": str(random.randint(100000, 999999)),
                        "infection_code": code,
                        "infection_name": name,
                        "ts": ts.strftime('%Y-%m-%d %H:%M:%S')
                    })
                if rows:
                    conn.execute(text(
                        """
                        INSERT INTO infection_events (facility_id, patient_id, infection_code, infection_name, event_timestamp)
                        VALUES (:facility_id, :patient_id, :infection_code, :infection_name, :ts)
                        """
                    ), rows)
                    conn.commit()
    except Exception:
        pass

@st.cache_data(ttl=30)
def get_events_df():
    try:
        with engine.connect() as conn:
            df = pd.read_sql(text("SELECT facility_id, event_timestamp, infection_name FROM infection_events"), conn)
            df['event_timestamp'] = pd.to_datetime(df['event_timestamp'])
            return df
    except Exception:
        cols=['facility_id','event_timestamp','infection_name']
        return pd.DataFrame(columns=cols)

# Seed up to ~1000 if needed
seed_demo_events(1000)

events_df = get_events_df()

# Sidebar filters
st.sidebar.header("Filters")
min_date = events_df['event_timestamp'].min().date() if not events_df.empty else date.today()
max_date = events_df['event_timestamp'].max().date() if not events_df.empty else date.today()
start, end = st.sidebar.date_input("Date range", (min_date, max_date)) if not events_df.empty else (date.today(), date.today())
selected_types = st.sidebar.multiselect("Infection types", sorted(events_df['infection_name'].unique()) if not events_df.empty else [], default=None)
state_choice = st.sidebar.multiselect("States", sorted({f['state'] for f in FACILITIES}), default=None)

# Process incoming messages
if st.session_state.ws_message_queue:
    msg = st.session_state.ws_message_queue.pop(0)
    try:
        payload = json.loads(msg)
        if payload.get('type') == 'outbreak_alert':
            data = payload['data']
            st.session_state.active_outbreaks[data['infection_name']] = data
            st.toast(f"Outbreak: {data['infection_name']} ({data['count']} in 24h)")
        elif payload.get('type') == 'care_gap_alert':
            data = payload['data']
            st.session_state.care_gaps.insert(0, data)
            st.toast(f"Care Gap for Patient {data['patient_id']}: {', '.join(data.get('gaps', [])[:1])}")
        st.rerun()
    except Exception:
        pass

# Mock care gaps if none yet (generate ~25 random)
if not st.session_state.care_gaps:
    mocked = []
    for _ in range(25):
        pat = str(random.randint(100000,999999))
        dx = random.choice([n for _, n in INFECTIONS])
        gaps = random.sample([g for g,_ in CARE_GAP_TEMPLATES], k=random.randint(1,2))
        recs = [r for g,r in CARE_GAP_TEMPLATES if g in gaps]
        mocked.append({"patient_id": pat, "diagnosis": dx, "gaps": gaps, "recommendations": recs})
    st.session_state.care_gaps = mocked

# Apply filters to local visuals
filtered_df = events_df.copy()
if not events_df.empty:
    if isinstance(start, date) and isinstance(end, date):
        mask = (filtered_df['event_timestamp'].dt.date >= start) & (filtered_df['event_timestamp'].dt.date <= end)
        filtered_df = filtered_df[mask]
    if selected_types:
        filtered_df = filtered_df[filtered_df['infection_name'].isin(selected_types)]
    if state_choice:
        allowed_fac = {f['id'] for f in FACILITIES if f['state'] in state_choice}
        filtered_df = filtered_df[filtered_df['facility_id'].isin(allowed_fac)]

# Header
st.markdown('<div class="title">🛡️ Outbreak Shield AI</div>', unsafe_allow_html=True)
st.markdown('<div class="subtitle">Protecting seniors against infections outbreak · Real-time infection intelligence for long-term care facilities</div>', unsafe_allow_html=True)

# KPIs (enhanced)
k1,k2,k3,k4 = st.columns(4)
with k1:
    st.markdown('<div class="kpi-card"><div class="kpi-label">Active Outbreaks</div><div class="kpi-value">{}</div></div>'.format(len(st.session_state.active_outbreaks)), unsafe_allow_html=True)
with k2:
    st.markdown('<div class="kpi-card"><div class="kpi-label">Care Gaps</div><div class="kpi-value">{}</div></div>'.format(len(st.session_state.care_gaps)), unsafe_allow_html=True)
with k3:
    total_cases = len(filtered_df) if not filtered_df.empty else 0
    st.markdown('<div class="kpi-card"><div class="kpi-label">Cases in Range</div><div class="kpi-value">{}</div></div>'.format(total_cases), unsafe_allow_html=True)
with k4:
    if not filtered_df.empty:
        d7 = filtered_df.set_index('event_timestamp').last('7D')
        v = len(d7)
    else:
        v = 0
    st.markdown('<div class="kpi-card"><div class="kpi-label">Last 7 Days</div><div class="kpi-value">{}</div></div>'.format(v), unsafe_allow_html=True)

# Facility risk scoring and hotspots
fac_df = filtered_df.groupby('facility_id').size().reset_index(name='cases') if not filtered_df.empty else pd.DataFrame(columns=['facility_id','cases'])
if not fac_df.empty:
    fac_df['care_gaps'] = [random.randint(0,5) for _ in range(len(fac_df))]
    fac_df['risk'] = fac_df['cases']*2 + fac_df['care_gaps']*3
    fac_df = fac_df.sort_values('risk', ascending=False)

h1,h2 = st.columns([2,1])
with h1:
    st.markdown('<div class="section-card"><span class="section-title">📈 Infection Activity</span>', unsafe_allow_html=True)
    if not filtered_df.empty:
        daily = filtered_df.set_index('event_timestamp').resample('D').size().reset_index(name='case_count')
        daily['MA7'] = daily['case_count'].rolling(7).mean()
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=daily['event_timestamp'], y=daily['case_count'], mode='lines', name='Daily', line=dict(color='#60a5fa'), fill='tozeroy', fillcolor='rgba(96,165,250,0.2)'))
        fig.add_trace(go.Scatter(x=daily['event_timestamp'], y=daily['MA7'], mode='lines', name='7-day MA', line=dict(color='#f59e0b')))
        fig.update_layout(margin=dict(l=10,r=10,t=10,b=10), legend=dict(orientation='h', y=1.1))
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No data for chart.")
    st.markdown('</div>', unsafe_allow_html=True)

with h2:
    st.markdown('<div class="section-card"><span class="section-title">🏥 Hotspots (Priority)</span>', unsafe_allow_html=True)
    if not fac_df.empty:
        top = fac_df.head(5)
        for _, row in top.iterrows():
            risk_class = 'risk-red' if row['risk']>=20 else ('risk-orange' if row['risk']>=12 else ('risk-yellow' if row['risk']>=6 else 'risk-green'))
            fac_meta = next((f for f in FACILITIES if f['id']==row['facility_id']), {"name":row['facility_id'],"state":""})
            st.markdown(f'<div class="hotspot-card {risk_class}"><div class="hotspot-title">{fac_meta["name"]}</div><div class="hotspot-sub">Risk: {int(row["risk"])}, Cases: {int(row["cases"])}, Care Gaps: {int(row["care_gaps"])}</div></div>', unsafe_allow_html=True)
    else:
        st.markdown('<span class="badge">No hotspots</span>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

# Treemap
c1,c2 = st.columns([2,1])
with c1:
    st.markdown('<div class="section-card"><span class="section-title">🧭 Infection Treemap</span>', unsafe_allow_html=True)
    if not filtered_df.empty:
        treemap_df = filtered_df.copy(); treemap_df['count']=1
        fig = px.treemap(treemap_df, path=['infection_name'], values='count', color='infection_name', color_discrete_sequence=px.colors.qualitative.Set3)
        fig.update_layout(margin=dict(l=10,r=10,t=10,b=10))
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No data for treemap.")
    st.markdown('</div>', unsafe_allow_html=True)

with c2:
    st.markdown('<div class="section-card"><span class="section-title">🧪 By Facility</span>', unsafe_allow_html=True)
    if not fac_df.empty:
        bar_df = fac_df.head(10).copy()
        fig = px.bar(bar_df, x='cases', y='facility_id', orientation='h', color='cases', color_continuous_scale='Reds')
        fig.update_layout(margin=dict(l=10,r=10,t=10,b=10))
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No facility data.")
    st.markdown('</div>', unsafe_allow_html=True)

# Alerts & Triage
a1, a2 = st.columns(2)
with a1:
    st.markdown('<div class="section-card"><span class="section-title">🚨 Active Outbreak Alerts</span>', unsafe_allow_html=True)
    if not st.session_state.active_outbreaks:
        st.markdown('<span class="badge badge-success">All clear</span>', unsafe_allow_html=True)
    else:
        for k, ob in st.session_state.active_outbreaks.items():
            st.markdown(f'<div class="outbreak-card"><div class="outbreak-title">{ob["infection_name"]}</div><div class="outbreak-count">{ob["count"]} cases / 24h</div><div class="badge">Facility: {ob["facility_id"]}</div></div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

with a2:
    st.markdown('<div class="section-card"><span class="section-title">📋 Care Gap Triage Queue</span>', unsafe_allow_html=True)
    if st.session_state.care_gaps:
        df = pd.DataFrame(st.session_state.care_gaps)
        st.dataframe(df[['patient_id','diagnosis','gaps','recommendations']], hide_index=True, use_container_width=True)
    else:
        st.markdown('<span class="badge">No care gaps</span>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

# Geo & Age breakdown by state (aggregate from facilities)
states_df = pd.DataFrame(FACILITIES)
states_cases = filtered_df.merge(states_df[['id','state','city','lat','lon']], left_on='facility_id', right_on='id', how='left') if not filtered_df.empty else pd.DataFrame()

if not states_cases.empty:
    st.markdown('<div class="section-card"><span class="section-title">🗺️ Geographic Spread</span>', unsafe_allow_html=True)
    map_cols = st.columns([2,1])
    with map_cols[0]:
        geo_sum = states_cases.groupby(['city','lat','lon']).size().reset_index(name='cases')
        fig_map = go.Figure()
        fig_map.add_trace(go.Scattergeo(
            lon=geo_sum['lon'], lat=geo_sum['lat'],
            text=geo_sum['city'] + "<br>Cases: " + geo_sum['cases'].astype(str),
            marker=dict(size=geo_sum['cases']*1.4, color=geo_sum['cases'], colorscale='Reds', line=dict(width=0.5, color='white')),
            hoverinfo='text'
        ))
        fig_map.update_layout(geo=dict(scope='usa', projection_type='albers usa', bgcolor='rgba(0,0,0,0)'), margin=dict(l=10,r=10,t=10,b=10))
        st.plotly_chart(fig_map, use_container_width=True)
    with map_cols[1]:
        fac_counts = states_cases.groupby('state').size().reset_index(name='cases').sort_values('cases', ascending=False)
        fig_state = px.bar(fac_counts, x='state', y='cases', color='cases', color_continuous_scale='Reds', title='Cases by State')
        fig_state.update_layout(margin=dict(l=10,r=10,t=30,b=10))
        st.plotly_chart(fig_state, use_container_width=True)

# Auto-refresh
time.sleep(2)
st.rerun() 