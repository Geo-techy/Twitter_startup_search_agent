"""
Startup Scout Dashboard
Run: streamlit run dashboard.py
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import os

st.set_page_config(
    page_title="Startup Scout",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Styles ─────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    .metric-card {
        background: #1e1e2e; border-radius: 12px;
        padding: 1rem 1.5rem; text-align: center;
    }
    .metric-val { font-size: 2rem; font-weight: 700; color: #cba6f7; }
    .metric-lbl { font-size: 0.8rem; color: #a6adc8; margin-top: 4px; }
    .tag {
        display: inline-block; background: #313244;
        border-radius: 6px; padding: 2px 8px;
        font-size: 0.75rem; color: #cdd6f4; margin: 2px;
    }
    .hiring-badge {
        background: #a6e3a1; color: #1e1e2e;
        border-radius: 6px; padding: 2px 8px; font-size: 0.75rem; font-weight: 600;
    }
</style>
""", unsafe_allow_html=True)


# ── Load data ──────────────────────────────────────────────────────────────────
CSV_PATH = "output/results.csv"

@st.cache_data(ttl=60)
def load_data():
    if not os.path.exists(CSV_PATH):
        return None
    df = pd.read_csv(CSV_PATH)
    df["is_hiring"] = df["is_hiring"].astype(bool)
    df["estimated_headcount"] = pd.to_numeric(df["estimated_headcount"], errors="coerce")
    return df

df = load_data()

if df is None or df.empty:
    st.title("🚀 Startup Scout")
    st.warning("No data yet. Run `python main.py` first to scrape startups.")
    st.stop()


# ── Sidebar filters ────────────────────────────────────────────────────────────
st.sidebar.title("🔧 Filters")

min_score = st.sidebar.slider("Min Fit Score", 0, 100, 40, step=5)

hiring_only = st.sidebar.toggle("Hiring only", value=False)

follower_range = st.sidebar.slider(
    "Follower Range",
    min_value=0,
    max_value=int(df["followers"].max()),
    value=(0, int(df["followers"].max())),
    step=100,
)

min_activity = st.sidebar.slider("Min Activity Score", 0, 100, 0, step=5)

max_days_since_post = st.sidebar.slider(
    "Active in last N days",
    min_value=1, max_value=180, value=90
)

locations = sorted(df["location"].dropna().unique().tolist())
selected_locations = st.sidebar.multiselect("Location", locations)

keyword_filter = st.sidebar.text_input("Search bio / name", placeholder="e.g. fintech, AI...")

st.sidebar.divider()
if st.sidebar.button("🗑️ Clear Cache & Reload"):
    st.cache_data.clear()
    st.rerun()


# ── Apply filters ──────────────────────────────────────────────────────────────
mask = (
    (df["score_total"] >= min_score) &
    (df["followers"].between(*follower_range)) &
    (df["score_activity"] >= min_activity) &
    (df["days_since_post"] <= max_days_since_post)
)
if hiring_only:
    mask &= df["is_hiring"]
if selected_locations:
    mask &= df["location"].isin(selected_locations)
if keyword_filter:
    kw = keyword_filter.lower()
    mask &= (
        df["name"].str.lower().str.contains(kw, na=False) |
        df["bio"].str.lower().str.contains(kw, na=False)
    )

filtered = df[mask].sort_values("score_total", ascending=False).reset_index(drop=True)


# ── Header ─────────────────────────────────────────────────────────────────────
st.title("🚀 Startup Scout")
st.caption(f"Last scraped: {df['scraped_at'].max()}  •  Showing {len(filtered)} of {len(df)} startups")
st.divider()


# ── KPI row ────────────────────────────────────────────────────────────────────
k1, k2, k3, k4, k5 = st.columns(5)

def kpi(col, val, label):
    col.markdown(f"""
    <div class="metric-card">
        <div class="metric-val">{val}</div>
        <div class="metric-lbl">{label}</div>
    </div>""", unsafe_allow_html=True)

kpi(k1, len(filtered), "Startups")
kpi(k2, filtered["is_hiring"].sum(), "Actively Hiring")
kpi(k3, f"{filtered['score_total'].mean():.0f}", "Avg Fit Score")
kpi(k4, (filtered["days_since_post"] <= 7).sum(), "Posted This Week")
kpi(k5, filtered["estimated_headcount"].notna().sum(), "Size Known")

st.divider()


# ── Charts ─────────────────────────────────────────────────────────────────────
col_a, col_b, col_c = st.columns(3)

with col_a:
    st.subheader("Score Distribution")
    fig = px.histogram(
        filtered, x="score_total", nbins=20,
        color_discrete_sequence=["#cba6f7"],
        labels={"score_total": "Fit Score"},
    )
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font_color="#cdd6f4", showlegend=False, margin=dict(t=10, b=10)
    )
    st.plotly_chart(fig, use_container_width=True)

with col_b:
    st.subheader("Score Breakdown (Top 20)")
    top20 = filtered.head(20)
    fig = go.Figure()
    for col, color in [
        ("score_hiring", "#f38ba8"),
        ("score_activity", "#a6e3a1"),
        ("score_profile", "#89b4fa"),
        ("score_growth", "#fab387"),
    ]:
        fig.add_trace(go.Bar(
            name=col.replace("score_", "").title(),
            x=top20["username"], y=top20[col],
            marker_color=color,
        ))
    fig.update_layout(
        barmode="stack",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font_color="#cdd6f4", margin=dict(t=10, b=10),
        legend=dict(orientation="h", y=-0.2),
        xaxis_tickangle=-45,
    )
    st.plotly_chart(fig, use_container_width=True)

with col_c:
    st.subheader("Followers vs Fit Score")
    fig = px.scatter(
        filtered, x="followers", y="score_total",
        hover_name="name", color="score_activity",
        size="posts_last_30d", size_max=20,
        color_continuous_scale="Purples",
        labels={"score_total": "Fit Score", "score_activity": "Activity"},
        log_x=True,
    )
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font_color="#cdd6f4", margin=dict(t=10, b=10),
    )
    st.plotly_chart(fig, use_container_width=True)

st.divider()


# ── Results table ──────────────────────────────────────────────────────────────
st.subheader(f"Startups ({len(filtered)})")

display_cols = {
    "name": "Name",
    "username": "Handle",
    "location": "Location",
    "followers": "Followers",
    "estimated_headcount": "Est. Size",
    "is_hiring": "Hiring?",
    "open_roles": "Open Roles",
    "posts_last_30d": "Posts/30d",
    "days_since_post": "Last Post (days)",
    "score_total": "Fit Score",
    "x_url": "X Profile",
    "website": "Website",
}

st.dataframe(
    filtered[list(display_cols.keys())].rename(columns=display_cols),
    use_container_width=True,
    height=500,
    column_config={
        "Fit Score": st.column_config.ProgressColumn(
            "Fit Score", min_value=0, max_value=100, format="%d"
        ),
        "Hiring?": st.column_config.CheckboxColumn("Hiring?"),
        "X Profile": st.column_config.LinkColumn("X Profile"),
        "Website": st.column_config.LinkColumn("Website"),
        "Followers": st.column_config.NumberColumn("Followers", format="%d"),
    },
    hide_index=True,
)

st.divider()


# ── Export ─────────────────────────────────────────────────────────────────────
col_exp1, col_exp2 = st.columns([1, 5])
with col_exp1:
    st.download_button(
        label="⬇️ Export CSV",
        data=filtered.to_csv(index=False),
        file_name="startup_scout_filtered.csv",
        mime="text/csv",
        use_container_width=True,
    )
with col_exp2:
    st.caption(f"Exporting {len(filtered)} rows with current filters applied.")
