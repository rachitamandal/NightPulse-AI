import os
import requests
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

# ==================================================
# CONFIGURATION
# ==================================================

try:
    BACKEND_URL = st.secrets["BACKEND_URL"]
except Exception:
    BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000")

BACKEND_URL = str(BACKEND_URL).rstrip("/")
API_URL = f"{BACKEND_URL}/api/v1/analytics"
DRILLDOWN_API_URL = f"{BACKEND_URL}/api/v1/drilldown"

st.set_page_config(
    page_title="NightPulse AI",
    page_icon="🌙",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ==================================================
# THEME SELECTION
# ==================================================

if "theme_mode" not in st.session_state:
    st.session_state.theme_mode = "Dark"

with st.sidebar:
    st.markdown("## 🌙 NightPulse AI")
    st.caption("Business Intelligence Platform")
    st.divider()
    st.markdown("### Appearance")

    theme = st.radio(
        "Choose Theme",
        ["Dark", "Light"],
        horizontal=True,
        index=0 if st.session_state.theme_mode == "Dark" else 1,
        key="theme_selector",
    )
    st.session_state.theme_mode = theme


def fetch_drilldown_data(city=None, store_id=None, hour=None, week_start=None, experiment_group=None):
    params = {}

    if city:
        params["city"] = city

    if store_id:
        params["store_id"] = store_id

    if hour is not None:
        params["hour"] = hour

    if week_start:
        params["week_start"] = week_start

    if experiment_group:
        params["experiment_group"] = experiment_group

    try:
        response = requests.get(
            DRILLDOWN_API_URL,
            params=params,
            timeout=30,
        )
        response.raise_for_status()
        return response.json()

    except requests.exceptions.RequestException as exc:
        st.error(f"Drill-down API error: {exc}")
        return None


DARK = theme == "Dark"

if DARK:
    BG = "#0B1020"
    SIDEBAR = "#10182B"
    CARD = "#151F35"
    CARD_ALT = "#192640"
    TEXT = "#F1F5FF"
    MUTED = "#9BAAC5"
    BORDER = "#283956"
    GRID = "#283956"
    PLOT_BG = "#111B30"
else:
    BG = "#F3F6FC"
    SIDEBAR = "#FFFFFF"
    CARD = "#FFFFFF"
    CARD_ALT = "#F7F9FE"
    TEXT = "#17233D"
    MUTED = "#64748B"
    BORDER = "#E0E7F1"
    GRID = "#E4EAF3"
    PLOT_BG = "#FFFFFF"

COLORS = [
    "#4F8CFF",
    "#8B5CF6",
    "#10B981",
    "#F59E0B",
    "#F472B6",
    "#06B6D4",
    "#EF6461",
]

# ==================================================
# GRADIENT CONFIGURATION
# ==================================================

if DARK:
    APP_GRADIENT = """
        radial-gradient(ellipse at 10% 0%, rgba(79,140,255,0.13), transparent 35%),
        radial-gradient(ellipse at 90% 10%, rgba(139,92,246,0.12), transparent 35%),
        linear-gradient(135deg, #0B1020, #10182B 55%, #11152A)
    """
    SIDEBAR_GRADIENT = "linear-gradient(180deg, #111B32, #15152C)"
    CARD_GRADIENT = "linear-gradient(135deg, #192943, #202344)"
    CARD_GRADIENTS = [
        "linear-gradient(135deg, #172E50, #253A65)",
        "linear-gradient(135deg, #30234F, #49316C)",
        "linear-gradient(135deg, #123D39, #185B50)",
        "linear-gradient(135deg, #49321F, #674329)",
        "linear-gradient(135deg, #472641, #663455)",
    ]
else:
    APP_GRADIENT = """
        radial-gradient(ellipse at 5% 0%, rgba(79,140,255,0.10), transparent 35%),
        radial-gradient(ellipse at 95% 5%, rgba(139,92,246,0.09), transparent 35%),
        linear-gradient(135deg, #F2F6FF, #F9F7FF 55%, #F0FAFA)
    """
    SIDEBAR_GRADIENT = "linear-gradient(180deg, #F0F4FF, #F8F4FF)"
    CARD_GRADIENT = "linear-gradient(135deg, #FFFFFF, #F1F5FF)"
    CARD_GRADIENTS = [
        "linear-gradient(135deg, #E8F1FF, #DCE8FF)",
        "linear-gradient(135deg, #F0E9FF, #E8DDFF)",
        "linear-gradient(135deg, #E3F8EF, #D5F2E6)",
        "linear-gradient(135deg, #FFF2DF, #FFE8CE)",
        "linear-gradient(135deg, #FFEAF4, #F9DDEC)",
    ]

# ==================================================
# PREMIUM GRADIENT CSS
# ==================================================

st.markdown(f"""
<style>
.stApp {{
    background: {APP_GRADIENT};
    color: {TEXT};
}}
section[data-testid="stSidebar"] {{
    background: {SIDEBAR_GRADIENT};
    border-right: 1px solid {BORDER};
}}
.block-container {{
    padding-top: 2rem;
    padding-bottom: 3rem;
    max-width: 1500px;
}}
h1, h2, h3, h4 {{
    color: {TEXT} !important;
    font-weight: 700 !important;
}}
p, label, span {{
    color: inherit;
}}
[data-testid="stMetric"] {{
    background: {CARD_GRADIENT};
    border: 1px solid {BORDER};
    border-radius: 15px;
    padding: 18px;
    box-shadow: 0 5px 20px rgba(0,0,0,0.06);
}}
[data-testid="stMetricLabel"] {{
    color: {MUTED} !important;
}}
[data-testid="stMetricValue"] {{
    color: {TEXT} !important;
}}
.metric-card {{
    background: {CARD_GRADIENT};
    border: 1px solid {BORDER};
    border-radius: 17px;
    padding: 21px;
    min-height: 125px;
    box-shadow: 0 6px 20px rgba(0,0,0,0.07);
    transition: transform 0.2s ease, box-shadow 0.2s ease;
}}
.metric-card:hover {{
    transform: translateY(-3px);
    box-shadow: 0 10px 25px rgba(0,0,0,0.12);
}}
.metric-label {{
    color: {MUTED};
    font-size: 13px;
    font-weight: 600;
    margin-bottom: 13px;
}}
.metric-value {{
    font-size: 27px;
    font-weight: 800;
    color: {TEXT};
    letter-spacing: -0.5px;
}}
.metric-help {{
    font-size: 12px;
    color: {MUTED};
    margin-top: 8px;
}}
.accent-blue {{
    border-left: 4px solid #4F8CFF;
    background: {CARD_GRADIENTS[0]};
}}
.accent-purple {{
    border-left: 4px solid #8B5CF6;
    background: {CARD_GRADIENTS[1]};
}}
.accent-green {{
    border-left: 4px solid #10B981;
    background: {CARD_GRADIENTS[2]};
}}
.accent-orange {{
    border-left: 4px solid #F59E0B;
    background: {CARD_GRADIENTS[3]};
}}
.accent-pink {{
    border-left: 4px solid #F472B6;
    background: {CARD_GRADIENTS[4]};
}}
.section-note {{
    background: {CARD_GRADIENTS[1]};
    border: 1px solid {BORDER};
    border-left: 4px solid #8B5CF6;
    padding: 18px;
    border-radius: 13px;
    color: {TEXT};
    margin: 12px 0;
}}
.hero {{
    background: linear-gradient(110deg, #172E59 0%, #49317C 48%, #126B69 100%);
    padding: 30px;
    border: 1px solid rgba(255,255,255,0.13);
    border-radius: 21px;
    margin-bottom: 20px;
    box-shadow: 0 12px 35px rgba(30,40,100,0.20);
}}
.hero h1 {{
    color: #FFFFFF !important;
    margin-bottom: 5px;
}}
.hero p {{
    color: #E0E9FF !important;
    margin-bottom: 0;
}}
div[data-testid="stRadio"] label {{
    color: {TEXT};
}}
.stButton button {{
    border-radius: 10px;
}}
div[data-testid="stPlotlyChart"] {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 15px;
    padding: 8px;
}}
hr {{
    border-color: {BORDER};
}}
</style>
""", unsafe_allow_html=True)

# ==================================================
# HELPER FUNCTIONS
# ==================================================

def money(value):
    """Format INR values safely, including missing values."""
    if value is None:
        return "N/A"
    try:
        return f"₹{float(value):,.2f}"
    except (TypeError, ValueError):
        return "N/A"


def metric_card(label, value, help_text="", accent="blue"):
    st.markdown(
        f"""
        <div class="metric-card accent-{accent}">
            <div class="metric-label">{label}</div>
            <div class="metric-value">{value}</div>
            <div class="metric-help">{help_text}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def answer(answers, key):
    item = answers.get(key, {})
    if not isinstance(item, dict):
        return None
    return item.get("answer")


def chart_theme(fig):
    fig.update_layout(
        template="plotly_dark" if DARK else "plotly_white",
        paper_bgcolor=BG,
        plot_bgcolor=PLOT_BG,
        font=dict(color=TEXT),
        margin=dict(l=20, r=20, t=55, b=25),
        legend=dict(bgcolor="rgba(0,0,0,0)"),
        xaxis=dict(gridcolor=GRID, zerolinecolor=GRID),
        yaxis=dict(gridcolor=GRID, zerolinecolor=GRID),
    )
    return fig


# ==================================================
# LOAD FASTAPI REPORT
# ==================================================

@st.cache_data(ttl=60)
def load_report():
    response = requests.get(API_URL, timeout=15)
    response.raise_for_status()
    return response.json()


# ==================================================
# SIDEBAR NAVIGATION
# ==================================================

with st.sidebar:
    st.divider()
    page = st.radio(
        "MAIN MENU",
        [
            "Executive Overview",
            "Night vs Day Analysis",
            "Profitability Dashboard",
            "Experiment Analysis",
            "Data Quality",
            "Ask NightPulse AI",
        ],
    )
    st.divider()
    st.markdown("### Platform Status")
    st.caption("🟢 Analytics Engine")
    st.caption("🟢 FastAPI Integration")
    st.caption("🟢 Streamlit Dashboard")
    st.divider()
    st.caption("NIGHTPULSE AI")
    st.caption("Business Intelligence Platform")


# ==================================================
# FETCH DATA
# ==================================================

try:
    report = load_report()
    answers = report.get("answers", {})
except requests.exceptions.ConnectionError:
    st.error("FastAPI backend is not running.")
    st.code(
        "cd backend\\python-engine\n"
        "python -m uvicorn src.api.main:app --reload"
    )
    st.stop()
except Exception as error:
    st.error(f"Unable to load analytics: {error}")
    st.stop()


# ==================================================
# HEADER
# ==================================================

st.markdown("""
<div class="hero">
    <h1>🌙 NightPulse AI</h1>
    <p>Night-time Delivery Analytics & Decision Intelligence</p>
</div>
""", unsafe_allow_html=True)

window = report.get("analysis_window", {})
if isinstance(window, dict):
    st.caption(
        f"📅 Analysis Period: "
        f"{window.get('start_date', 'N/A')} "
        f"to {window.get('end_date', 'N/A')}"
    )

st.divider()


# ==================================================
# 1. EXECUTIVE OVERVIEW
# ==================================================

if page == "Executive Overview":
    st.subheader("📊 Executive Overview")
    st.caption("Your business performance at a glance.")

    q1 = answer(answers, "Q1_cleaned_delivered_orders_all_16_weeks")
    q2 = answer(answers, "Q2_net_gmv_by_city_since_launch")
    q4 = answer(answers, "Q4_night_vs_day_aov_since_launch")
    q5 = answer(answers, "Q5_night_vs_day_on_time_percentage")

    columns = st.columns(4)
    metrics = [
        (
            "Delivered Orders",
            f"{q1:,}" if q1 is not None else "N/A",
            "Unique delivered orders",
            "blue",
        ),
        (
            "Night AOV",
            money(q4["night_aov_inr"]) if q4 else "N/A",
            "Average night order value",
            "purple",
        ),
        (
            "Day AOV",
            money(q4["day_aov_inr"]) if q4 else "N/A",
            "Average day order value",
            "green",
        ),
        (
            "Night On-time",
            f"{q5['night']['on_time_percentage']}%" if q5 else "N/A",
            "On-time delivery percentage",
            "orange",
        ),
    ]

    for col, item in zip(columns, metrics):
        with col:
            metric_card(*item)

    st.divider()
    st.subheader("ðŸ™ï¸ City-wise Net GMV")

    if q2:
        fig = px.bar(
            x=[x["city"] for x in q2],
            y=[x["net_gmv_inr"] for x in q2],
            color=[x["city"] for x in q2],
            color_discrete_sequence=COLORS,
            text_auto=".2s",
            labels={
                "x": "City",
                "y": "Net GMV (INR)",
                "color": "City",
            },
            title="Net GMV Distribution Across Cities",
        )
        fig.update_layout(showlegend=False)
        st.plotly_chart(chart_theme(fig), width="stretch")

    st.divider()
    st.subheader("💡 Business Highlights")

    q6 = answer(answers, "Q6_night_vs_day_contribution_margin_per_order")
    q7 = answer(answers, "Q7_city_with_lowest_night_contribution_margin_per_order")
    q9 = answer(answers, "Q9_night_vs_day_refund_rate")

    if q6:
        metric_card(
            "Night Contribution per Order",
            money(q6["night"]["contribution_margin_per_order_inr"]),
            "After allocated fixed night-store costs",
            "pink",
        )

    if q7:
        st.warning(f"Lowest night contribution per order city: {q7}")

    if q9:
        c1, c2 = st.columns(2)
        with c1:
            metric_card(
                "Night Refund Rate",
                f"{q9['night']['refund_rate_percentage']}%",
                accent="orange",
            )
        with c2:
            metric_card(
                "Day Refund Rate",
                f"{q9['day']['refund_rate_percentage']}%",
                accent="green",
            )


# ==================================================
# 2. NIGHT VS DAY ANALYSIS
# ==================================================

elif page == "Night vs Day Analysis":
    st.subheader("🌗 Night vs Day Analysis")
    st.caption("Understand the differences between night and day operations.")

    q4 = answer(answers, "Q4_night_vs_day_aov_since_launch")
    q5 = answer(answers, "Q5_night_vs_day_on_time_percentage")
    q9 = answer(answers, "Q9_night_vs_day_refund_rate")

    if q4:
        st.markdown("### Average Order Value")
        fig = go.Figure()
        fig.add_trace(go.Bar(
            x=["Night", "Day"],
            y=[q4["night_aov_inr"], q4["day_aov_inr"]],
            marker_color=[COLORS[0], COLORS[2]],
            text=[money(q4["night_aov_inr"]), money(q4["day_aov_inr"])],
            textposition="auto",
        ))
        st.plotly_chart(chart_theme(fig), width="stretch")

    if q5:
        st.markdown("### On-time Delivery Performance")
        fig = go.Figure()
        fig.add_trace(go.Bar(
            x=["Night", "Day"],
            y=[
                q5["night"]["on_time_percentage"],
                q5["day"]["on_time_percentage"],
            ],
            marker_color=[COLORS[4], COLORS[1]],
            text=[
                f"{q5['night']['on_time_percentage']}%",
                f"{q5['day']['on_time_percentage']}%",
            ],
            textposition="auto",
        ))
        fig.update_layout(yaxis_title="On-time Delivery (%)")
        st.plotly_chart(chart_theme(fig), width="stretch")

    if q9:
        st.markdown("### Refund Rate Comparison")
        c1, c2 = st.columns(2)
        with c1:
            metric_card(
                "Night Refund Rate",
                f"{q9['night']['refund_rate_percentage']}%",
                accent="orange",
            )
        with c2:
            metric_card(
                "Day Refund Rate",
                f"{q9['day']['refund_rate_percentage']}%",
                accent="green",
            )

    st.info(
        "Night Share and Night Repeat Rate are currently unavailable "
        "because their report answers are null."
    )


# ==================================================
# 3. PROFITABILITY DASHBOARD
# ==================================================

elif page == "Profitability Dashboard":
    st.subheader("💰 Profitability Dashboard")

    q6_item = answers.get(
        "Q6_night_vs_day_contribution_margin_per_order",
        {},
    )
    q6 = answer(answers, "Q6_night_vs_day_contribution_margin_per_order")
    q2 = answer(answers, "Q2_net_gmv_by_city_since_launch")
    q7 = answer(answers, "Q7_city_with_lowest_night_contribution_margin_per_order")

    if q6:
        night = q6["night"]
        day = q6["day"]

        st.markdown("### Contribution Margin per Order")
        c1, c2 = st.columns(2)

        with c1:
            metric_card(
                "Night Contribution",
                money(night["contribution_margin_per_order_inr"]),
                "Per order",
                "pink",
            )
        with c2:
            metric_card(
                "Day Contribution",
                money(day["contribution_margin_per_order_inr"]),
                "Per order",
                "green",
            )

        fig = go.Figure()
        fig.add_trace(go.Bar(
            x=["Night", "Day"],
            y=[
                night["contribution_margin_per_order_inr"],
                day["contribution_margin_per_order_inr"],
            ],
            marker_color=[COLORS[4], COLORS[2]],
            text=[
                money(night["contribution_margin_per_order_inr"]),
                money(day["contribution_margin_per_order_inr"]),
            ],
            textposition="auto",
        ))
        fig.update_layout(
            title="Contribution Margin Comparison",
            yaxis_title="INR per Order",
        )
        st.plotly_chart(chart_theme(fig), width="stretch")

        st.markdown("### Night Cost Breakdown")
        cost_names = [
            "Net Revenue",
            "Rider Cost",
            "Packaging Cost",
            "Night Store Cost",
        ]
        cost_values = [
            night["net_revenue_after_refunds_inr"],
            -night["rider_cost_inr"],
            -night["packaging_cost_inr"],
            -night["night_store_cost_inr"],
        ]

        fig = go.Figure()
        fig.add_trace(go.Bar(
            x=cost_names,
            y=cost_values,
            marker_color=COLORS[:4],
        ))
        fig.update_layout(
            title="Night Contribution Cost Components",
            yaxis_title="INR",
        )
        st.plotly_chart(chart_theme(fig), width="stretch")

        assumptions = q6_item.get("cost_assumptions", {})
        st.markdown("### Cost Assumptions")
        a1, a2, a3 = st.columns(3)

        with a1:
            metric_card(
                "Night-enabled Stores",
                str(assumptions.get("night_enabled_stores", "N/A")),
                accent="blue",
            )
        with a2:
            metric_card(
                "Calendar Nights",
                str(assumptions.get("calendar_nights_since_launch_inclusive", "N/A")),
                accent="purple",
            )
        with a3:
            metric_card(
                "Total Night Store Cost",
                money(assumptions.get("total_night_store_cost_inr")),
                accent="orange",
            )

        # Fixed: use Markdown instead of indented raw HTML.
        st.markdown(
            f"""
**Important Business Interpretation**

Night contribution before fixed store costs:

**{money(night.get('contribution_before_store_cost_inr'))}**

After allocating fixed night-store costs, the final contribution becomes:

**{money(night.get('contribution_margin_inr'))}**

A negative final contribution does not mean each night order is intrinsically unprofitable.
"""
        )

    # ==================================================
    # 24-HOUR PROFITABILITY INTELLIGENCE
    # ==================================================

    hourly_item = answers.get("M2_hourly_unit_economics", {})
    hourly_data = hourly_item.get("answer", [])

    if isinstance(hourly_data, list) and hourly_data:
        st.markdown("### 24-Hour Profitability Intelligence")
        st.caption("Contribution margin per order across all 24 hourly bands.")

        hourly_data = sorted(hourly_data, key=lambda x: x.get("hour", 0))

        hour_labels = [item.get("hour_label", "Unknown") for item in hourly_data]
        margins = [item.get("contribution_margin_per_order_inr") for item in hourly_data]
        order_counts = [item.get("orders", 0) for item in hourly_data]
        periods = [str(item.get("period", "day")).title() for item in hourly_data]

        bar_colors = [
            COLORS[4] if period == "Night" else COLORS[2]
            for period in periods
        ]

        fig = go.Figure()
        fig.add_trace(go.Bar(
            x=hour_labels,
            y=margins,
            marker_color=bar_colors,
            text=[
                f"₹{value:.2f}" if value is not None else "N/A"
                for value in margins
            ],
            textposition="outside",
            customdata=[
                [orders, period]
                for orders, period in zip(order_counts, periods)
            ],
            hovertemplate=(
                "<b>%{x}</b><br>"
                "Contribution/order: %{y}<br>"
                "Orders: %{customdata[0]:,}<br>"
                "Period: %{customdata[1]}"
                "<extra></extra>"
            ),
        ))

        fig.add_hline(
            y=0,
            line_dash="dash",
            line_color="gray",
            opacity=0.8,
        )
        fig.update_layout(
            title="Hourly Contribution Margin per Order",
            xaxis_title="Hour (IST)",
            yaxis_title="Contribution Margin (₹ / Order)",
            height=480,
            showlegend=False,
        )
        st.plotly_chart(chart_theme(fig), width="stretch")

        st.caption(
            "Night-store fixed costs are allocated equally "
            "across 00:00â€“04:00 for hourly reporting."
        )

        # Hourly order volume
        fig = go.Figure()
        fig.add_trace(go.Bar(
            x=hour_labels,
            y=order_counts,
            marker_color=bar_colors,
            hovertemplate=(
                "<b>%{x}</b><br>"
                "Orders: %{y:,}"
                "<extra></extra>"
            ),
        ))
        fig.update_layout(
            title="Order Volume by Hour",
            xaxis_title="Hour (IST)",
            yaxis_title="Delivered Orders",
            height=380,
            showlegend=False,
        )
        st.plotly_chart(chart_theme(fig), width="stretch")

    if q2:
        st.markdown("### City-wise Net GMV")
        fig = px.bar(
            x=[x["city"] for x in q2],
            y=[x["net_gmv_inr"] for x in q2],
            color=[x["city"] for x in q2],
            color_discrete_sequence=COLORS,
            labels={
                "x": "City",
                "y": "Net GMV (INR)",
            },
        )
        fig.update_layout(showlegend=False)
        st.plotly_chart(chart_theme(fig), width="stretch")

    if q7:
        st.warning(f"Lowest night contribution per order city: {q7}")



    # ==================================================
    # M5. CITY → STORE → HOUR DRILL-DOWN
    # ==================================================

    st.divider()
    st.markdown("### 🔎 Interactive City → Store → Hour Drill-down")
    st.caption(
        "Explore actual order volume, revenue, costs and contribution "
        "margin at city, store and hourly levels."
    )

    # Fetch filter options
    initial_data = fetch_drilldown_data()

    if initial_data:
        filter_options = initial_data["filter_options"]

        cities = filter_options["cities"]

        selected_city = st.selectbox(
            "Select City",
            options=cities,
            key="m5_city",
        )

        city_stores = [
            store for store in filter_options["stores"]
            if store["city"] == selected_city
        ]

        store_labels = ["All Stores"] + [
            store["store_id"] for store in city_stores
        ]

        selected_store_label = st.selectbox(
            "Select Store",
            options=store_labels,
            key="m5_store",
        )

        selected_store = (
            None if selected_store_label == "All Stores"
            else selected_store_label
        )

        hour_options = ["All Hours"] + list(range(24))

        selected_hour_label = st.selectbox(
            "Select Hour (IST)",
            options=hour_options,
            key="m5_hour",
        )

        selected_hour = (
            None if selected_hour_label == "All Hours"
            else selected_hour_label
        )

        week_options = ["All Weeks"] + filter_options["weeks"]
        selected_week_label = st.selectbox(
            "Select Week",
            options=week_options,
            key="m5_week",
        )
        selected_week = (
            None if selected_week_label == "All Weeks"
            else selected_week_label
        )

        group_options = ["All Groups"] + filter_options["experiment_groups"]
        selected_group_label = st.selectbox(
            "Experiment Group",
            options=group_options,
            key="m5_experiment_group",
        )
        selected_group = (
            None if selected_group_label == "All Groups"
            else selected_group_label
        )

        drilldown = fetch_drilldown_data(
            city=selected_city,
            store_id=selected_store,
            hour=selected_hour,
            week_start=selected_week,
            experiment_group=selected_group,
        )

        if drilldown:
            metrics = drilldown["analysis"]

            st.markdown("#### 📊 Selected Segment Performance")

            c1, c2, c3 = st.columns(3)

            with c1:
                metric_card(
                    "Delivered Orders",
                    f"{metrics['orders']:,}",
                )

            with c2:
                metric_card(
                    "Net GMV",
                    f"₹{metrics['net_gmv']:,.0f}",
                )

            with c3:
                metric_card(
                    "AOV",
                    f"₹{metrics['aov']:,.2f}",
                )

            if selected_group:
                st.info(
                    "Experiment-group view: contribution metrics exclude "
                    "shared night-store fixed costs because these costs "
                    "cannot be attributed to an individual customer group."
                )

            c4, c5, c6 = st.columns(3)

            with c4:
                metric_card(
                    "Contribution Margin",
                    f"₹{metrics['contribution_margin']:,.0f}",
                )

            with c5:
                metric_card(
                    (
                        "Contribution Before Shared Store Cost / Order"
                        if selected_group
                        else "Contribution / Order"
                    ),
                    f"₹{metrics['contribution_per_order']:,.2f}",
                )

            with c6:
                metric_card(
                    "On-time Delivery",
                    f"{metrics['on_time_rate_percent']:.2f}%",
                )

            st.markdown("#### 💰 Financial Breakdown")

            financial_data = {
                "Metric": [
                    "GMV",
                    "Refund GMV",
                    "Discount",
                    "Delivery Fee",
                    "Net Revenue After Refunds",
                    "Rider Cost",
                    "Packaging Cost",
                    "Contribution Before Store Cost",
                    "Night Store Fixed Cost",
                    "Final Contribution Margin",
                ],
                "Amount (₹)": [
                    metrics["gmv"],
                    metrics["refund_gmv"],
                    metrics["discount"],
                    metrics["delivery_fee"],
                    metrics["net_revenue_after_refunds"],
                    -metrics["rider_cost"],
                    -metrics["packaging_cost"],
                    metrics["contribution_before_store_cost"],
                    -metrics["night_store_cost"],
                    metrics["contribution_margin"],
                ],
            }

            st.dataframe(
                financial_data,
                use_container_width=True,
                hide_index=True,
            )

            st.markdown("#### 📦 Customer & Delivery Insights")

            c7, c8 = st.columns(2)

            with c7:
                metric_card(
                    "Repeat Customer Rate",
                    f"{metrics['repeat_rate_percent']:.2f}%",
                )

            with c8:
                metric_card(
                    "On-time Orders",
                    f"{metrics['on_time_orders']:,}",
                )

            st.caption(
                "Fixed night-store costs include zero-order store-nights. "
                "Hourly allocation is divided equally across 00:00â€“03:00. "
                "Repeat rate is calculated within the selected data segment."
            )



# ==================================================
# 4. EXPERIMENT ANALYSIS
# ==================================================

elif page == "Experiment Analysis":
    st.subheader("🧪 Free Delivery Experiment")
    st.caption("Compare free-delivery and control customer groups.")

    q12 = answer(
        answers,
        "Q12_free_delivery_experiment_night_orders_per_assigned_user",
    )

    if q12:
        groups = q12["groups"]
        free = groups["free_delivery"]
        control = groups["control"]

        c1, c2, c3 = st.columns(3)
        with c1:
            metric_card(
                "Free Delivery",
                f"{free['night_orders_per_assigned_user']:.4f}",
                "Night orders per assigned user",
                "green",
            )
        with c2:
            metric_card(
                "Control",
                f"{control['night_orders_per_assigned_user']:.4f}",
                "Night orders per assigned user",
                "blue",
            )
        with c3:
            metric_card(
                "Relative Lift",
                f"+{q12['relative_lift_percentage']}%",
                "Observed relative difference",
                "purple",
            )

        st.divider()
        st.markdown("### Group Comparison")

        fig = go.Figure()
        fig.add_trace(go.Bar(
            x=["Free Delivery", "Control"],
            y=[
                free["night_orders_per_assigned_user"],
                control["night_orders_per_assigned_user"],
            ],
            marker_color=[COLORS[2], COLORS[0]],
            text=[
                f"{free['night_orders_per_assigned_user']:.4f}",
                f"{control['night_orders_per_assigned_user']:.4f}",
            ],
            textposition="auto",
        ))
        st.plotly_chart(chart_theme(fig), width="stretch")

        st.markdown("### Statistical Results")
        c1, c2 = st.columns(2)

        with c1:
            metric_card(
                "Absolute Lift",
                f"{q12['absolute_lift_night_orders_per_user']:.6f}",
                "Additional night orders per assigned user",
                "green",
            )
            ci = q12["absolute_lift_95_percent_confidence_interval"]
            st.write(f"95% CI: {ci['lower']:.6f} to {ci['upper']:.6f}")

        with c2:
            metric_card(
                "Welch p-value",
                f"{q12['welch_two_sided_p_value']:.3e}",
                "Two-sided statistical test",
                "purple",
            )
            st.write(
                "Statistically significant at 5%: "
                + (
                    "Yes"
                    if q12["statistically_significant_at_5_percent"]
                    else "No"
                )
            )

        balance = q12["allocation_balance_check"]
        st.markdown("### Allocation Balance")
        c1, c2 = st.columns(2)

        with c1:
            metric_card(
                "Free Delivery Allocation",
                f"{balance['free_delivery_allocation_percentage']}%",
                accent="green",
            )
        with c2:
            metric_card(
                "Control Allocation",
                f"{balance['control_allocation_percentage']}%",
                accent="blue",
            )

        st.info(q12.get("interpretation_note", ""))


# ==================================================
# 5. DATA QUALITY
# ==================================================

elif page == "Data Quality":
    st.subheader("ðŸ›¡ï¸ Data Quality & Validation")
    st.caption("Monitor the reliability of your analytics data.")

    q10 = answer(answers, "Q10_duplicate_order_rows_removed")
    q11 = answer(answers, "Q11_raw_rows_with_timezone_stamps")
    q1 = answer(answers, "Q1_cleaned_delivered_orders_all_16_weeks")

    c1, c2, c3 = st.columns(3)

    with c1:
        metric_card(
            "Delivered Orders",
            f"{q1:,}" if q1 is not None else "N/A",
            "Canonicalized orders",
            "blue",
        )
    with c2:
        metric_card(
            "Duplicate Rows Removed",
            f"{q10:,}" if q10 is not None else "N/A",
            "Exact duplicate rows",
            "orange",
        )
    with c3:
        metric_card(
            "Timezone-stamped Rows",
            f"{q11:,}" if q11 is not None else "N/A",
            "Raw dataset records",
            "purple",
        )

    st.divider()
    st.markdown("### Validation Details")
    validation = report.get("validation", {})
    st.json(validation)

    st.markdown("### Methodology Notes")
    notes = report.get("methodology_notes", [])

    if isinstance(notes, list):
        for note in notes:
            st.write(f"â€¢ {note}")
    else:
        st.write(notes)


# ==================================================
# ASK NIGHTPULSE AI
# ==================================================

elif page == "Ask NightPulse AI":
    st.title("Ask NightPulse AI")
    st.caption(
        "Your AI business analyst — ask questions about "
        "night operations, profitability, experiments and growth."
    )

    st.info(
        "Answers are generated using NightPulse's verified analytics report. "
        "AI recommendations are decision support, not a substitute for "
        "business validation."
    )

    suggested_questions = [
        "Why are night operations unprofitable after store costs?",
        "Which city needs the most attention at night?",
        "Which night hours are most profitable?",
        "Should we continue free delivery at night?",
        "What are your top 3 CFO recommendations?",
    ]

    st.markdown("#### Try asking")

    cols = st.columns(2)
    for index, question in enumerate(suggested_questions):
        with cols[index % 2]:
            if st.button(question, key=f"ask_suggestion_{index}", use_container_width=True):
                st.session_state["nightpulse_pending_question"] = question

    if "nightpulse_chat_history" not in st.session_state:
        st.session_state["nightpulse_chat_history"] = []

    for message in st.session_state["nightpulse_chat_history"]:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    user_question = st.chat_input(
        "Ask NightPulse AI anything about your business..."
    )

    pending_question = st.session_state.pop(
        "nightpulse_pending_question", None
    )

    question = user_question or pending_question

    if question:
        st.session_state["nightpulse_chat_history"].append(
            {"role": "user", "content": question}
        )

        with st.chat_message("user"):
            st.markdown(question)

        with st.chat_message("assistant"):
            with st.spinner("NightPulse AI is analysing your business data..."):
                try:
                    response = requests.post(
                        f"{BACKEND_URL}/api/v1/ask",
                        json={"question": question},
                        timeout=90,
                    )
                    response.raise_for_status()
                    result = response.json()
                    ai_answer = result.get(
                        "answer", "No answer was returned."
                    )
                    st.markdown(ai_answer)

                except requests.exceptions.HTTPError:
                    try:
                        error_detail = response.json().get(
                            "detail", "AI request failed."
                        )
                    except Exception:
                        error_detail = "AI service returned an error."
                    ai_answer = f"**AI service error:** {error_detail}"
                    st.error(ai_answer)

                except requests.exceptions.Timeout:
                    ai_answer = (
                        "The AI request timed out. Please try again."
                    )
                    st.warning(ai_answer)

                except requests.exceptions.RequestException:
                    ai_answer = (
                        "Could not connect to the NightPulse AI backend."
                    )
                    st.error(ai_answer)

        st.session_state["nightpulse_chat_history"].append(
            {"role": "assistant", "content": ai_answer}
        )


# ==================================================
# FOOTER
# ==================================================

st.divider()
st.caption("🌙 NightPulse AI | Business Intelligence & Decision Platform")
st.caption("Python Analytics Engine â€¢ FastAPI â€¢ Streamlit â€¢ Plotly")






