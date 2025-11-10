import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import numpy as np

# =====================================================
# Helper: Detect NA gaps in the original series
# =====================================================
def detect_gaps(ts):
    """
    Detect missing gaps in the original Modal_Price series.
    Returns list of dicts: start_idx, end_idx, length, start_date, end_date.
    """
    gaps = []
    s = ts["Modal_Price"]
    is_na = s.isna().values
    n = len(s)
    i = 0

    while i < n:
        if is_na[i]:
            start = i
            while i < n and is_na[i]:
                i += 1
            end = i
            gaps.append({
                "start_idx": start,
                "end_idx": end,
                "length": end - start,
                "start_date": ts["Arrival_Date"].iloc[start],
                "end_date": ts["Arrival_Date"].iloc[end - 1],
            })
        else:
            i += 1
    return gaps


# =====================================================
# Page setup
# =====================================================
st.set_page_config(page_title="Interactive Time Series Visualizer", layout="wide")
st.title("Interactive Time Series Visualizer")
st.sidebar.header("Select Filters")

# =====================================================
# Load dataframe
# =====================================================
CSV_PATH = "/Users/aftaabhussain/crop_time_series/Notebooks/Imputed_data.csv"

@st.cache_data
def load_data(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["Arrival_Date"] = pd.to_datetime(df["Arrival_Date"], errors="coerce")

    # Create imputed flag if missing
    if "is_imputed" not in df.columns:
        df["is_imputed"] = (
            df["Modal_Price"].isna() & df["Modal_Price_filled"].notna()
        ).astype(int)

    return df

df_full = load_data(CSV_PATH)

# =====================================================
# Cascading filters
# =====================================================
state = st.sidebar.selectbox("State", sorted(df_full["State"].dropna().unique()))

district = st.sidebar.selectbox(
    "District",
    sorted(df_full.loc[df_full["State"] == state, "District"].dropna().unique())
)

market = st.sidebar.selectbox(
    "Market",
    sorted(df_full.loc[(df_full["State"] == state) &
                       (df_full["District"] == district), "Market"]
           .dropna().unique())
)

commodity = st.sidebar.selectbox(
    "Commodity",
    sorted(df_full.loc[(df_full["State"] == state) &
                       (df_full["District"] == district) &
                       (df_full["Market"] == market), "Commodity"]
           .dropna().unique())
)

variety = st.sidebar.selectbox(
    "Variety",
    sorted(df_full.loc[(df_full["State"] == state) &
                       (df_full["District"] == district) &
                       (df_full["Market"] == market) &
                       (df_full["Commodity"] == commodity), "Variety"]
           .dropna().unique())
)

grade = st.sidebar.selectbox(
    "Grade",
    sorted(df_full.loc[(df_full["State"] == state) &
                       (df_full["District"] == district) &
                       (df_full["Market"] == market) &
                       (df_full["Commodity"] == commodity) &
                       (df_full["Variety"] == variety), "Grade"]
           .dropna().unique())
)

# =====================================================
# Filter Data
# =====================================================
filtered_df = df_full.loc[
    (df_full["State"] == state) &
    (df_full["District"] == district) &
    (df_full["Market"] == market) &
    (df_full["Commodity"] == commodity) &
    (df_full["Variety"] == variety) &
    (df_full["Grade"] == grade)
].copy()

if filtered_df.empty:
    st.error("❌ This combination does not exist in the dataset.")
    st.stop()

ts = filtered_df.sort_values("Arrival_Date")
ts["is_imputed"] = (
    ts["Modal_Price"].isna() & ts["Modal_Price_filled"].notna()
).astype(int)

# Gap detection
gaps = detect_gaps(ts)

# =====================================================
# Sidebar Visualization Controls
# =====================================================
st.sidebar.subheader("Visualization Options")

show_line = st.sidebar.checkbox("Show Filled Line", True)
show_original = st.sidebar.checkbox("Show Original Data Points", True)
show_imputed = st.sidebar.checkbox("Show Imputed Points", True)
show_gaps = st.sidebar.checkbox("Highlight Long Gaps (Shading)", True)
show_annotations = st.sidebar.checkbox("Show Gap Size Labels", True)

# =====================================================
# Tabs for comparison
# =====================================================
tab1, tab2, tab3 = st.tabs(["Original Only", "Imputed Only", "Overlay"])


# =====================================================
# Figure Generator
# =====================================================
def build_figure(mode="overlay"):
    fig = go.Figure()

    # ---- 1. Shade BIG gaps ----
    if show_gaps:
        for g in gaps:
            if g["length"] > 30:  # LONG off-season gap
                fig.add_vrect(
                    x0=g["start_date"],
                    x1=g["end_date"],
                    fillcolor="red",
                    opacity=0.08,
                    line_width=0,
                    layer="below",
                )

    # ---- 2. Continuous filled line ----
    if show_line and mode != "original":
        fig.add_trace(go.Scatter(
            x=ts["Arrival_Date"],
            y=ts["Modal_Price_filled"],
            mode="lines",
            name="Filled Series",
            line=dict(width=2, color="black"),
            connectgaps=True
        ))

    # ---- 3. Blue original points ----
    if show_original and mode != "imputed":
        orig = ts.loc[ts["is_imputed"] == 0]
        fig.add_trace(go.Scatter(
            x=orig["Arrival_Date"],
            y=orig["Modal_Price_filled"],
            mode="markers",
            name="Original",
            marker=dict(color="blue", size=7),
        ))

    # ---- 4. Red imputed points ----
    if show_imputed and mode != "original":
        imp = ts.loc[ts["is_imputed"] == 1]
        fig.add_trace(go.Scatter(
            x=imp["Arrival_Date"],
            y=imp["Modal_Price_filled"],
            mode="markers",
            name="Imputed",
            marker=dict(color="red", size=9, symbol="circle-open", line=dict(width=2)),
        ))

    # ---- 5. Gap annotations ----
    if show_annotations:
        ymax = ts["Modal_Price_filled"].max()

        for g in gaps:
            mid_date = g["start_date"] + (g["end_date"] - g["start_date"]) / 2
            fig.add_annotation(
                x=mid_date,
                y=ymax,
                text=f"Gap: {g['length']} days",
                showarrow=False,
                font=dict(color="red"),
                bgcolor="white",
                opacity=0.7
            )

    # Layout
    fig.update_layout(
        title="Original vs Imputed Prices",
        xaxis_title="Date",
        yaxis_title="Modal Price",
        hovermode="x unified"
    )
    fig.update_xaxes(rangeslider_visible=True)
    return fig


# =====================================================
# Render all three tabs
# =====================================================
with tab1:
    st.subheader("Original Data Only")
    st.plotly_chart(build_figure("original"), use_container_width=True)

with tab2:
    st.subheader("Imputed Series Only")
    st.plotly_chart(build_figure("imputed"), use_container_width=True)

with tab3:
    st.subheader("Overlay View")
    st.plotly_chart(build_figure("overlay"), use_container_width=True)