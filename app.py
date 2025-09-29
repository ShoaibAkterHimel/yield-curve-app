import os, io, time, numpy as np, pandas as pd, plotly.graph_objects as go, streamlit as st
from datetime import date, datetime
import requests

# =========================
# Helpers: Data Loading
# =========================
@st.cache_data(show_spinner=False)
def load_from_google_sheets(sheet_id: str, sheet_name: str = "Sheet1") -> pd.DataFrame:
    url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&sheet={sheet_name}"
    return pd.read_csv(url)

@st.cache_data(show_spinner=False)
def load_from_drive_file_id(file_id: str) -> pd.DataFrame:
    # Requires the file to be shared "Anyone with the link"
    url = f"https://drive.google.com/uc?export=download&id={file_id}"
    content = requests.get(url, timeout=60).content
    bio = io.BytesIO(content)
    try:
        return pd.read_csv(bio)
    except Exception:
        bio.seek(0)
        return pd.read_excel(bio)

@st.cache_data(show_spinner=False)
def load_from_url_csv(url: str) -> pd.DataFrame:
    return pd.read_csv(url)

def load_from_upload(uploaded) -> pd.DataFrame:
    if uploaded is None: return None
    bio = io.BytesIO(uploaded.read())
    if uploaded.name.lower().endswith(".csv"):
        return pd.read_csv(bio)
    return pd.read_excel(bio)

def prep_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    # Expect columns (any casing): Remaining Maturity, Market Yield, Settlement Date
    colmap = {c.strip().lower(): c for c in df.columns}
    need = ["remaining maturity","market yield","settlement date"]
    missing = [k for k in need if k not in colmap]
    if missing:
        raise KeyError(f"Missing columns: {missing}. Found: {list(df.columns)}")
    df = df.rename(columns={
        colmap["remaining maturity"]: "re_mat_years",
        colmap["market yield"]: "yield_raw",
        colmap["settlement date"]: "settlementdate"
    })
    df["settlementdate"] = pd.to_datetime(df["settlementdate"], errors="coerce")
    df["re_mat_years"]   = pd.to_numeric(df["re_mat_years"], errors="coerce")
    df["yield_raw"]      = pd.to_numeric(df["yield_raw"], errors="coerce")
    # if given in decimals (0.08) convert to %
    df["yield_pct"]      = np.where(df["yield_raw"].between(0,1), df["yield_raw"]*100, df["yield_raw"])
    df = df.dropna(subset=["settlementdate","re_mat_years","yield_pct"])
    df = df[(df["re_mat_years"]>0) & (df["yield_pct"]>0)]
    df["date_key"] = df["settlementdate"].dt.date
    return df

def nearest_available(target_date, available_dates):
    if target_date in available_dates: return target_date
    return min(available_dates, key=lambda d: abs(pd.Timestamp(d) - pd.Timestamp(target_date)))

def theme_params(theme="Light"):
    if theme == "Light":
        return dict(
            bg="#FFFFFF", grid="#CFCFCF", title="#111111", template="plotly_white",
            line1="#1F2D3D", mark1="#2E86AB", edge1="#222222",
            line2="#5A5A5A", mark2="#E5533D", edge2="#222222",
            lineS="#222222", markS="#2E86AB", edgeS="#222222",
            light=True
        )
    else:
        return dict(
            bg="#000000", grid="#444444", title="#FFFFFF", template="plotly_dark",
            line1="#CFE3FF", mark1="#56CCF2", edge1="#FFFFFF",
            line2="#B0B0B0", mark2="#FFB347", edge2="#FFFFFF",
            lineS="#E0E0E0", markS="#FFB347", edgeS="#FFFFFF",
            light=False
        )

def date_badge(text, P):
    return dict(
        x=0.02, y=0.97, xref="paper", yref="paper",
        text=f"<b>{text}</b>", showarrow=False,
        font=dict(size=16, color=P["title"]),
        bgcolor=("rgba(255,255,255,0.85)" if P["light"] else "rgba(0,0,0,0.60)"),
        bordercolor=P["title"], borderwidth=1, borderpad=6
    )

def to_html_download(fig, filename="figure.html"):
    html = fig.to_html(include_plotlyjs="cdn", full_html=True)
    b = html.encode("utf-8")
    st.download_button("Download chart (HTML)", data=b, file_name=filename, mime="text/html")

# =========================
# UI
# =========================
st.set_page_config(page_title="GSOM Yield Curves", layout="wide")
st.title("GSOM Yield Curves — Team App")

with st.expander("Data Source", expanded=True):
    source = st.selectbox("Choose a source", ["Google Sheets (ID)", "Google Drive file ID", "HTTP CSV URL", "Upload file"], index=0)
    df_raw = None
    if source == "Google Sheets (ID)":
        sid = st.text_input("Sheet ID (e.g. 1dVbg_...)", value="")
        sname = st.text_input("Tab name", value="Sheet1")
        if st.button("Load from Google Sheets", type="primary"):
            with st.spinner("Loading from Google Sheets..."):
                df_raw = load_from_google_sheets(sid.strip(), sname.strip())
    elif source == "Google Drive file ID":
        fid = st.text_input("Drive file ID (share as 'Anyone with link')", value="")
        if st.button("Load from Drive ID", type="primary"):
            with st.spinner("Downloading from Drive..."):
                df_raw = load_from_drive_file_id(fid.strip())
    elif source == "HTTP CSV URL":
        url = st.text_input("Public CSV URL", value="")
        if st.button("Load from URL", type="primary"):
            with st.spinner("Loading from URL..."):
                df_raw = load_from_url_csv(url.strip())
    else:
        upl = st.file_uploader("Upload CSV or Excel", type=["csv","xlsx","xls"])
        if upl is not None:
            df_raw = load_from_upload(upl)

if df_raw is None:
    st.info("Load a dataset to proceed. Expected columns: Remaining Maturity, Market Yield, Settlement Date.")
    st.stop()

# Clean & cache
try:
    df = prep_dataframe(df_raw)
except Exception as e:
    st.error(f"Error preparing data: {e}")
    st.stop()

# Build cache of curves
curve_cache = {d: g.sort_values("re_mat_years").copy() for d,g in df.groupby("date_key")}
available_dates = sorted(curve_cache.keys())
st.success(f"Loaded {len(df):,} rows. Dates: {available_dates[0]} → {available_dates[-1]} ({len(available_dates)} days)")

# Controls
colA, colB, colC, colD = st.columns([1,1,1,1])
theme = colA.selectbox("Theme", ["Light","Dark"], index=0)
default_date = available_dates[-1]
d1 = colB.date_input("Date 1", value=default_date, min_value=available_dates[0], max_value=available_dates[-1])
d2 = colC.date_input("Date 2", value=default_date, min_value=available_dates[0], max_value=available_dates[-1])
play = colD.toggle("Auto-play animation", value=False)
P = theme_params(theme)

# Prepare series with nearest date substitution
def get_xy(d):
    used = nearest_available(d, available_dates)
    day = curve_cache[used]
    x = day["re_mat_years"].to_numpy()
    y = day["yield_pct"].to_numpy()
    return used, x, y

used1, x1, y1 = get_xy(d1)
used2, x2, y2 = get_xy(d2)

# =========================
# Two-line static compare
# =========================
fig2 = go.Figure()
fig2.add_trace(go.Scatter(
    x=x1, y=y1, mode="lines+markers", name=f"Treasury — {used1}",
    line=dict(color=P["line1"], width=3, shape="linear"),
    marker=dict(color=P["mark1"], size=8, line=dict(color=P["edge1"], width=1), symbol="circle"),
    hovertemplate="<b>Treasury Instrument</b><br>Remaining maturity: %{x:.2f}<br>Market yield: %{y:.2f}%<br>"
                  f"Settlement: {used1}<extra></extra>"
))
fig2.add_trace(go.Scatter(
    x=x2, y=y2, mode="lines+markers", name=f"Treasury — {used2}",
    line=dict(color=P["line2"], width=3, shape="linear"),
    marker=dict(color=P["mark2"], size=8, line=dict(color=P["edge2"], width=1), symbol="circle"),
    hovertemplate="<b>Treasury Instrument</b><br>Remaining maturity: %{x:.2f}<br>Market yield: %{y:.2f}%<br>"
                  f"Settlement: {used2}<extra></extra>"
))
fig2.update_layout(
    title="GSOM Yield Curve — Two Dates",
    xaxis_title="Remaining Maturity",
    yaxis_title="Market Yield (%)",
    template=P["template"], plot_bgcolor=P["bg"], paper_bgcolor=P["bg"],
    font=dict(family="Arial, sans-serif", size=15, color=P["title"]),
    legend=dict(orientation="h", y=1.02, x=1, xanchor="right", yanchor="bottom"),
    margin=dict(l=60, r=30, t=60, b=50)
)
fig2.update_yaxes(tickmode="array", tickvals=list(range(0,17)), range=[0,16],
                  showgrid=True, gridcolor=P["grid"], zeroline=False)
fig2.update_xaxes(showgrid=True, gridcolor=P["grid"], zeroline=False)

st.subheader("Static comparison (two lines)")
st.plotly_chart(fig2, use_container_width=True)
to_html_download(fig2, filename="gsom_two_dates.html")

# =========================
# Animated curve: d1 -> d2
# =========================
d1_, d2_ = (d1, d2) if d1 <= d2 else (d2, d1)
span = [d for d in available_dates if d1_ <= d <= d2_]
if not span:
    st.warning("No available data between the selected dates.")
    st.stop()

init_d = span[0]
x0 = curve_cache[init_d]["re_mat_years"].to_numpy()
y0 = curve_cache[init_d]["yield_pct"].to_numpy()

figA = go.Figure(
    data=[go.Scatter(
        x=x0, y=y0, mode="lines+markers", name=f"Treasury — {init_d}",
        line=dict(color=P["lineS"], width=3, shape="linear"),
        marker=dict(color=P["markS"], size=8, line=dict(color=P["edgeS"], width=1), symbol="circle"),
        hovertemplate="<b>Treasury Instrument</b><br>Remaining maturity: %{x:.2f}<br>Market yield: %{y:.2f}%<br>"
                      f"Settlement: {init_d}<extra></extra>"
    )]
)
frames, steps = [], []
for d in span:
    xd = curve_cache[d]["re_mat_years"].to_numpy()
    yd = curve_cache[d]["yield_pct"].to_numpy()
    frames.append(go.Frame(
        data=[go.Scatter(
            x=xd, y=yd, mode="lines+markers", name=f"Treasury — {d}",
            line=dict(color=P["lineS"], width=3, shape="linear"),
            marker=dict(color=P["markS"], size=8, line=dict(color=P["edgeS"], width=1), symbol="circle"),
            hovertemplate="<b>Treasury Instrument</b><br>Remaining maturity: %{x:.2f}<br>Market yield: %{y:.2f}%<br>"
                          f"Settlement: {d}<extra></extra>"
        )],
        name=str(d),
        layout=dict(annotations=[date_badge(str(d), P)])
    ))
    steps.append(dict(method="animate", args=[[str(d)], {"mode":"immediate","frame":{"duration":0, "redraw":True},"transition":{"duration":200}}], label=str(d)))
figA.frames = frames

figA.update_layout(
    title=f"GSOM Yield Curve — Animation ({span[0]} → {span[-1]})",
    xaxis=dict(title="Remaining Maturity", showgrid=True, gridcolor=P["grid"], zeroline=False),
    yaxis=dict(title="Market Yield (%)", showgrid=True, gridcolor=P["grid"], zeroline=False,
               tickmode="array", tickvals=list(range(0,17)), range=[0,16]),
    template=P["template"], plot_bgcolor=P["bg"], paper_bgcolor=P["bg"],
    font=dict(family="Arial, sans-serif", size=15, color=P["title"]),
    margin=dict(l=60, r=30, t=80, b=50),
    annotations=[date_badge(str(init_d), P)],
    updatemenus=[dict(
        type="buttons",
        showactive=False,
        buttons=[
            dict(label="▶ Play", method="animate",
                 args=[None, {"frame": {"duration": 600, "redraw": True},
                              "fromcurrent": True, "transition": {"duration": 200}}]),
            dict(label="⏸ Pause", method="animate",
                 args=[[None], {"frame": {"duration": 0, "redraw": False},
                                "mode": "immediate"}])
        ],
        x=1, xanchor="right", y=1.18, yanchor="top"
    )]
)

st.subheader("Animated single curve (Date 1 → Date 2)")
st.plotly_chart(figA, use_container_width=True)
to_html_download(figA, filename="gsom_animation.html")

st.caption("Tip: Share this app via Streamlit Community Cloud or Hugging Face Spaces. Ensure Google Drive files are shared with 'Anyone with the link' if using Drive IDs.")