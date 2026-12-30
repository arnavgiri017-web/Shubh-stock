import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from data_provider_updated import load_stock_data, resolve_symbol, get_company_logo
from analysis import add_indicators, calculate_risk, build_technical_summary
from tomorrow_analysis import render_tomorrow_prep
from today_analysis import render_today_analyst
from paper_trading import account_snapshot, ensure_paper_state, execute_paper_order, paper_performance_summary, realized_pnl_history, reset_paper_accounts, trade_reflection
from research_workspace import render_research_workspace
from news_ui import render_news_desk
from product_tiers import FEATURES, PLAN_FEATURES, FREE, PRO


# ---------------------------------------------------------
# PAGE + THEME
# ---------------------------------------------------------
st.set_page_config(
    page_title="Shubh Stocks",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    :root { color-scheme: dark; }
    .stApp {
        background:
          radial-gradient(ellipse at 12% 0%, rgba(31, 104, 75, .16), transparent 34%),
          linear-gradient(145deg, #070b0d 0%, #080d10 52%, #080d0c 100%);
        color: #e8f0ed;
    }
    .block-container { padding-top: 1.45rem; padding-bottom: 3rem; max-width: 1820px; }
    [data-testid="stHeader"] { background: rgba(7, 11, 13, .82); }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0b1215 0%, #0a1012 100%);
        border-right: 1px solid #1d3030;
    }
    [data-testid="stSidebar"] > div:first-child { padding-top: 1.4rem; }
    h1, h2, h3, h4 { color: #f1f7f4; letter-spacing: -.025em; }
    h1 { font-weight: 780; }
    h2, h3 { font-weight: 720; }
    p, label, [data-testid="stMarkdownContainer"] { color: #d5e2dc; }
    .brand { display:flex; gap:13px; align-items:center; margin: 2px 0 8px; }
    .brand-mark {
        width:46px; height:46px; border-radius:14px;
        background: linear-gradient(145deg, #b8f5d8 0%, #4acb96 55%, #1d805d 100%);
        display:flex; align-items:center; justify-content:center;
        color:#06140e; font-size:28px; font-weight:900;
        box-shadow: 0 8px 26px rgba(62, 207, 148, .16);
    }
    .brand-title { font-size:1.48rem; font-weight:850; letter-spacing:.075em; color:#f3faf6; }
    .brand-sub { font-size:.68rem; letter-spacing:.19em; color:#78dcb0; font-weight:750; }
    .muted { color:#8fa69c; font-size:.84rem; letter-spacing:.035em; }
    .section-kicker {
        color:#7ddbb2; font-size:.67rem; letter-spacing:.19em;
        font-weight:800; text-transform:uppercase; margin: .15rem 0 .7rem;
    }
    [data-testid="stMetric"] {
        background: linear-gradient(145deg, rgba(18, 31, 32, .96), rgba(12, 21, 23, .96));
        border: 1px solid #263b3b;
        padding: 15px 17px; border-radius: 15px;
        box-shadow: 0 8px 24px rgba(0,0,0,.13);
        min-height: 104px;
    }
    [data-testid="stMetricLabel"] { color:#91aaa0; font-size:.76rem; font-weight:650; }
    [data-testid="stMetricValue"] { color:#c5f5dc; font-weight:760; letter-spacing:-.035em; }
    [data-testid="stMetricDelta"] { font-size:.78rem; }
    .stButton button, .stDownloadButton button {
        border-radius:10px; border:1px solid #2b4542;
        background:#111d20; color:#e6f1ec; font-weight:680;
        transition: all .16s ease;
    }
    .stButton button:hover, .stDownloadButton button:hover {
        border-color:#62c99d; color:#c7f7df; background:#142722;
    }
    .stButton button[kind="primary"] {
        background:linear-gradient(135deg,#b7f2d4,#64d6a2);
        color:#07150e; border:0; box-shadow:0 5px 18px rgba(77,205,147,.13);
    }
    .stButton button[kind="primary"]:hover { background:#c9f8df; color:#06130b; }
    div[data-testid="stTabs"] button {
        color:#9eb3aa; font-weight:650; padding-top:.7rem; padding-bottom:.7rem;
    }
    div[data-testid="stTabs"] button[aria-selected="true"] {
        color:#9aefc4; border-bottom-color:#6bd6a4;
    }
    div[data-testid="stExpander"] {
        border:1px solid #253a39; border-radius:13px;
        background:rgba(13, 23, 24, .72);
    }
    [data-testid="stDataFrame"], [data-testid="stTable"] {
        border:1px solid #263b3b; border-radius:12px; overflow:hidden;
    }
    [data-baseweb="input"] > div, [data-baseweb="select"] > div,
    [data-baseweb="textarea"] > div {
        background:#101a1d; border-color:#2a4140; border-radius:10px;
    }
    [data-testid="stRadio"] label, [data-testid="stCheckbox"] label,
    [data-testid="stToggle"] label { color:#c6d6ce; }
    [data-testid="stAlert"] { border-radius:12px; }
    hr { border-color:#203332; margin:1.2rem 0; }
    small, .stCaption, [data-testid="stCaptionContainer"] { color:#829a90; }
    /* Calm, consistent surfaces: detailed without adding more controls. */
    [data-testid="stSidebar"] .stRadio > label { font-weight: 700; }
    [data-testid="stSidebar"] [role="radiogroup"] { gap: .25rem; }
    [data-testid="stSidebar"] [role="radiogroup"] label {
        padding: .48rem .62rem; border-radius: 9px; margin: 0;
    }
    [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
        background: rgba(51, 174, 119, .13);
        border: 1px solid rgba(86, 218, 157, .35);
    }
    [data-testid="stExpander"] summary { font-weight: 650; }
    [data-testid="stMetric"] { min-height: 94px; }
    .stock-search-note { color:#8fa69c; font-size:.78rem; }
    @media (max-width: 900px) {
        .block-container { padding-left:1rem; padding-right:1rem; }
        .brand-title { font-size:1.25rem; }
    }

    /* V4 visual system: premium terminal depth, clearer hierarchy, same simple workflow. */
    .stApp {
      background:
        radial-gradient(ellipse at 78% -8%, rgba(42,132,99,.18), transparent 31%),
        radial-gradient(ellipse at 8% 22%, rgba(28,83,76,.12), transparent 30%),
        linear-gradient(145deg,#060a0c 0%,#091112 48%,#07100e 100%);
    }
    .block-container { max-width: 1880px; padding-top: 1.15rem; }
    [data-testid="stSidebar"] {
      background: linear-gradient(180deg,#0b1416 0%,#091113 100%);
      border-right: 1px solid rgba(104,160,139,.19);
    }
    .brand-mark {
      position:relative; overflow:hidden; gap:3px;
      width:46px;height:46px;border-radius:13px;
      background:linear-gradient(145deg,#c6ffe1 0%,#68dda9 55%,#237d5b 100%);
      box-shadow:0 0 0 1px rgba(157,255,207,.2),0 9px 28px rgba(64,210,146,.2);
      font-size:0;
    }
    .brand-mark:before {
      content:""; position:absolute; left:10px; bottom:10px;
      width:5px;height:10px;border-radius:2px;background:#082016;
      box-shadow:8px -6px 0 #082016,16px -13px 0 #082016;
    }
    .brand-mark:after {
      content:"";position:absolute;width:15px;height:15px;right:7px;top:7px;
      border-top:3px solid #082016;border-right:3px solid #082016;
      transform:rotate(-4deg);border-radius:2px;
    }
    .brand-title { letter-spacing:.105em; }
    .brand-sub { letter-spacing:.22em; }
    .workspace-ribbon {
      display:flex;align-items:center;justify-content:space-between;gap:12px;
      padding:10px 14px;margin:5px 0 18px;border:1px solid #233c37;
      border-radius:12px;background:linear-gradient(100deg,rgba(17,39,33,.9),rgba(12,24,26,.78));
    }
    .ribbon-label {color:#a5bdb1;font-size:.68rem;letter-spacing:.17em;font-weight:800;}
    .ribbon-value {color:#d8f7e7;font-size:.82rem;font-weight:700;margin-top:2px;}
    .ribbon-status {color:#8be5b6;font-size:.7rem;letter-spacing:.09em;font-weight:800;}
    .stock-identity {
      padding:13px 16px;border:1px solid #29433d;border-radius:15px;
      background:linear-gradient(115deg,rgba(19,39,34,.94),rgba(12,23,25,.94));
      box-shadow:0 10px 30px rgba(0,0,0,.13);
    }
    .stock-identity [data-testid="stMarkdownContainer"] {margin:0;}
    [data-testid="stMetric"] {
      background:linear-gradient(145deg,rgba(19,35,34,.98),rgba(11,21,23,.98));
      border:1px solid rgba(82,124,109,.34);
      border-radius:13px;padding:13px 15px;min-height:96px;
      box-shadow:inset 0 1px 0 rgba(255,255,255,.018),0 8px 24px rgba(0,0,0,.12);
    }
    [data-testid="stMetricValue"] {font-size:1.45rem;}
    div[data-testid="stTabs"] {border-bottom:1px solid #223a34;}
    div[data-testid="stTabs"] button[aria-selected="true"] {
      color:#a8f2ca;border-bottom:2px solid #69dba5;
    }
    [data-testid="stPlotlyChart"] {
      border:1px solid rgba(68,107,94,.3);border-radius:14px;
      background:rgba(8,17,16,.48);padding:5px;
    }
    [data-testid="stExpander"] {
      border:1px solid rgba(72,111,98,.34);
      background:linear-gradient(145deg,rgba(15,28,28,.88),rgba(10,19,21,.86));
    }
    .stButton button, .stDownloadButton button {min-height:2.55rem;}
    .stButton button[kind="primary"] {font-weight:800;letter-spacing:.01em;}
    .section-kicker {margin-top:.35rem;}
    @media (max-width:900px) {
      .workspace-ribbon {align-items:flex-start;flex-direction:column;}
      .block-container {padding-top:.8rem;}
    }


    /* Dashboard refresh: stronger hierarchy inspired by the approved V4 mockup. */
    .hero-title {font-size:clamp(2rem,4vw,3.35rem);font-weight:900;letter-spacing:-.055em;line-height:1.02;color:#f4fbf7;margin:.25rem 0 .35rem;}
    .hero-title span {color:#61e6a8;}
    .hero-tagline {color:#80e5b5;font-size:.72rem;font-weight:850;letter-spacing:.23em;margin-bottom:.45rem;}
    .market-card {border:1px solid #203a34;border-radius:13px;padding:13px 15px;background:linear-gradient(135deg,rgba(16,32,29,.95),rgba(9,19,21,.95));min-height:90px;}
    .market-name {font-size:.76rem;font-weight:800;color:#dcebe3;letter-spacing:.04em;}
    .market-value {font-size:1.23rem;font-weight:850;color:#f1fbf5;margin-top:5px;}
    .market-change {font-size:.75rem;font-weight:750;margin-top:1px;}
    .dashboard-card {height:100%;border:1px solid rgba(72,111,98,.36);border-radius:14px;padding:15px 16px;background:linear-gradient(145deg,rgba(15,29,28,.96),rgba(9,18,20,.96));}
    .dashboard-card-title {font-size:.88rem;font-weight:800;color:#eaf7ef;margin-bottom:10px;}
    .dashboard-card-kicker {font-size:.64rem;letter-spacing:.18em;font-weight:850;color:#79dcae;margin-bottom:7px;}
    .dashboard-card-copy {font-size:.82rem;color:#b8cbc1;line-height:1.5;}
    .dashboard-number {font-size:1.55rem;font-weight:900;color:#80edb8;letter-spacing:-.035em;}
    .dashboard-divider {height:1px;background:#203530;margin:9px 0;}
    .stApp [data-testid="stMetric"] {transition:border-color .15s ease, transform .15s ease;}
    .stApp [data-testid="stMetric"]:hover {border-color:rgba(105,220,164,.55);}
    @media (max-width:700px) {
      .hero-tagline {font-size:.62rem;letter-spacing:.15em;}
      .market-card {min-height:78px;padding:10px;}
      .market-value {font-size:1.02rem;}
    }


    /* Mobile-first layout: stack dashboard panels and prevent sideways scrolling. */
    @media (max-width: 768px) {
      .block-container {
        padding: .65rem .65rem 2rem !important;
        max-width: 100% !important;
      }
      [data-testid="stHorizontalBlock"] {
        flex-wrap: wrap !important;
        gap: .7rem !important;
      }
      [data-testid="stHorizontalBlock"] > [data-testid="column"] {
        flex: 1 1 100% !important;
        width: 100% !important;
        min-width: 100% !important;
        max-width: 100% !important;
      }
      .hero-title { font-size: 2rem !important; line-height: 1.05 !important; }
      .hero-tagline { font-size: .58rem !important; letter-spacing: .12em !important; }
      .brand { gap: 9px !important; }
      .brand-mark { width: 40px !important; height: 40px !important; }
      .workspace-ribbon { padding: 10px 12px !important; margin-bottom: 12px !important; }
      .market-card { min-height: 0 !important; padding: 11px 13px !important; }
      .market-value { font-size: 1.12rem !important; }
      .stock-identity { padding: 12px !important; }
      [data-testid="stMetric"] { min-height: 0 !important; padding: 11px 12px !important; }
      [data-testid="stMetricValue"] { font-size: 1.25rem !important; }
      [data-testid="stPlotlyChart"], .js-plotly-plot, .plot-container, .svg-container {
        max-width: 100% !important;
      }
      [data-testid="stDataFrame"] { max-width: 100% !important; overflow-x: auto !important; }
      .stButton button, .stDownloadButton button { width: 100% !important; }
      html, body, [data-testid="stAppViewContainer"] { overflow-x: hidden !important; }
    }


    /* V5 UI polish: sharper hierarchy, richer surfaces, and clearer focus states. */
    :root {
      --ss-bg: #070d0e;
      --ss-panel: rgba(15, 29, 28, .94);
      --ss-line: rgba(111, 163, 140, .24);
      --ss-mint: #7ce8b5;
      --ss-muted: #91aaa0;
    }
    .stApp {
      background:
        radial-gradient(ellipse at 50% -18%, rgba(83, 204, 151, .16), transparent 42%),
        radial-gradient(ellipse at 100% 42%, rgba(37, 105, 82, .10), transparent 35%),
        linear-gradient(155deg, #060b0d 0%, #091213 54%, #07100e 100%);
    }
    .block-container { padding-top: 1.35rem; padding-bottom: 3.4rem; }
    [data-testid="stSidebar"] {
      background: linear-gradient(180deg, #0c1718 0%, #091113 100%);
      border-right: 1px solid var(--ss-line);
      box-shadow: 12px 0 36px rgba(0, 0, 0, .12);
    }
    .brand-mark {
      border-radius: 15px;
      box-shadow: 0 0 0 1px rgba(156, 255, 207, .24), 0 10px 34px rgba(63, 211, 148, .23);
    }
    .brand-title { text-shadow: 0 4px 22px rgba(116, 234, 179, .12); }
    h1, h2, h3 { text-wrap: balance; }
    h1 { letter-spacing: -.045em; }
    h2 { letter-spacing: -.035em; }
    .section-kicker { color: var(--ss-mint); }
    [data-testid="stMetric"] {
      position: relative;
      overflow: hidden;
      background: linear-gradient(145deg, rgba(19, 38, 35, .98), rgba(10, 20, 22, .98));
      border: 1px solid rgba(113, 169, 143, .27);
      border-radius: 16px;
      box-shadow: 0 12px 30px rgba(0, 0, 0, .16), inset 0 1px 0 rgba(255,255,255,.025);
      transition: border-color .18s ease, box-shadow .18s ease, transform .18s ease;
    }
    [data-testid="stMetric"]:hover {
      border-color: rgba(124, 232, 181, .58);
      box-shadow: 0 14px 34px rgba(0, 0, 0, .2), 0 0 22px rgba(85, 214, 154, .06);
      transform: translateY(-1px);
    }
    [data-testid="stMetricLabel"] { color: #9bb4a8; letter-spacing: .035em; }
    [data-testid="stMetricValue"] { color: #d1f9e2; }
    .market-card, .dashboard-card, .stock-identity {
      border-color: rgba(111, 163, 140, .28);
      box-shadow: 0 12px 30px rgba(0, 0, 0, .14), inset 0 1px 0 rgba(255,255,255,.025);
    }
    .market-card {
      background: linear-gradient(135deg, rgba(19, 39, 34, .98), rgba(9, 20, 22, .98));
      border-radius: 15px;
    }
    .dashboard-card { border-radius: 16px; }
    [data-testid="stPlotlyChart"] {
      border: 1px solid rgba(112, 170, 145, .3);
      border-radius: 16px;
      background: linear-gradient(145deg, rgba(11, 23, 22, .92), rgba(7, 14, 16, .92));
      box-shadow: 0 14px 34px rgba(0, 0, 0, .16);
      padding: 7px;
    }
    [data-baseweb="input"] > div, [data-baseweb="select"] > div,
    [data-baseweb="textarea"] > div {
      background: rgba(12, 24, 25, .98);
      border: 1px solid rgba(105, 153, 132, .32);
      border-radius: 12px;
      min-height: 2.8rem;
    }
    [data-baseweb="input"] > div:focus-within,
    [data-baseweb="select"] > div:focus-within,
    [data-baseweb="textarea"] > div:focus-within {
      border-color: #70dca9;
      box-shadow: 0 0 0 2px rgba(112, 220, 169, .12);
    }
    .stButton button, .stDownloadButton button {
      border-radius: 12px;
      min-height: 2.7rem;
      border-color: rgba(112, 166, 143, .34);
      background: linear-gradient(145deg, #142522, #101b1d);
      transition: transform .16s ease, border-color .16s ease, box-shadow .16s ease;
    }
    .stButton button:hover, .stDownloadButton button:hover {
      transform: translateY(-1px);
      border-color: #79e4b3;
      box-shadow: 0 8px 22px rgba(53, 181, 123, .10);
    }
    .stButton button[kind="primary"] {
      background: linear-gradient(135deg, #c5f9dc 0%, #78e4b2 58%, #4cc88f 100%);
      color: #07150e;
      box-shadow: 0 7px 22px rgba(75, 204, 143, .16);
    }
    div[data-testid="stTabs"] button {
      border-radius: 10px 10px 0 0;
      padding-left: .9rem;
      padding-right: .9rem;
    }
    div[data-testid="stTabs"] button[aria-selected="true"] {
      color: #b7f6d2;
      border-bottom: 2px solid #76e2ae;
      background: linear-gradient(180deg, rgba(80, 193, 139, .09), transparent);
    }
    div[data-testid="stExpander"] {
      border: 1px solid rgba(104, 157, 134, .27);
      border-radius: 14px;
      background: linear-gradient(145deg, rgba(15, 29, 28, .82), rgba(9, 18, 20, .9));
    }
    [data-testid="stDataFrame"], [data-testid="stTable"] {
      border: 1px solid rgba(104, 157, 134, .27);
      border-radius: 13px;
      background: rgba(10, 19, 21, .72);
    }
    [data-testid="stAlert"] { border-radius: 13px; }
    .workspace-ribbon {
      border-color: rgba(117, 184, 151, .28);
      background: linear-gradient(100deg, rgba(20, 47, 38, .94), rgba(11, 24, 26, .9));
      box-shadow: 0 10px 28px rgba(0, 0, 0, .12);
    }
    .hero-title { text-shadow: 0 8px 34px rgba(0, 0, 0, .24); }
    a { color: #8ce9ba; }
    a:hover { color: #c5f9dc; }
    @media (prefers-reduced-motion: reduce) {
      *, *::before, *::after { transition: none !important; animation: none !important; }
    }
    @media (max-width: 768px) {
      .block-container { padding: .7rem .7rem 2.2rem !important; }
      [data-testid="stMetric"]:hover, .stButton button:hover { transform: none; }
    }


    /* V6 interface refinement: clearer navigation, calmer spacing, and responsive controls. */
    .block-container { max-width: 1640px; padding-left: clamp(1rem, 2.5vw, 2.5rem); padding-right: clamp(1rem, 2.5vw, 2.5rem); }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { line-height: 1.45; }
    [data-testid="stSidebar"] [role="radiogroup"] { gap: .38rem !important; }
    [data-testid="stSidebar"] [role="radiogroup"] label {
      min-height: 2.65rem; align-items: center; border: 1px solid transparent;
      transition: background .16s ease, border-color .16s ease;
    }
    [data-testid="stSidebar"] [role="radiogroup"] label:hover {
      background: rgba(111, 226, 174, .07); border-color: rgba(111, 226, 174, .16);
    }
    [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
      background: linear-gradient(100deg, rgba(75, 196, 137, .17), rgba(35, 91, 69, .09));
      border-color: rgba(113, 229, 174, .36);
      box-shadow: inset 3px 0 0 #7ce8b5;
    }
    h1 { font-size: clamp(1.8rem, 3vw, 2.45rem) !important; line-height: 1.12 !important; margin-bottom: .45rem !important; }
    h2 { font-size: clamp(1.35rem, 2.2vw, 1.8rem) !important; line-height: 1.2 !important; }
    h3 { font-size: 1.13rem !important; }
    [data-testid="stMarkdownContainer"] p { line-height: 1.58; }
    [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"] { min-width: 0; }
    [data-testid="stMetric"] { padding: 1rem 1.05rem; }
    [data-testid="stMetricLabel"] p { font-size: .74rem; font-weight: 700; letter-spacing: .045em; }
    [data-testid="stMetricValue"] { font-variant-numeric: tabular-nums; }
    [data-testid="stPlotlyChart"] { overflow: hidden; }
    [data-testid="stDataFrame"] { overflow: hidden; }
    [data-testid="stExpander"] summary { padding-top: .2rem; padding-bottom: .2rem; }
    [data-testid="stAlert"] p { line-height: 1.5; }
    [data-testid="stTextInput"] label, [data-testid="stSelectbox"] label,
    [data-testid="stNumberInput"] label, [data-testid="stTextArea"] label { font-weight: 700; color: #c5d9ce; }
    .stButton button:focus-visible, .stDownloadButton button:focus-visible,
    [data-baseweb="input"] > div:focus-within, [data-baseweb="select"] > div:focus-within {
      outline: 2px solid #8cf0bd !important; outline-offset: 2px;
    }
    .stButton button[kind="primary"] { color: #06170f !important; }
    .stButton button:disabled { opacity: .48; cursor: not-allowed; }
    .section-kicker { display: inline-block; padding: .28rem .55rem; border-radius: 6px;
      background: rgba(105, 220, 164, .075); border: 1px solid rgba(105, 220, 164, .13); }
    .workspace-ribbon { backdrop-filter: blur(10px); }
    .stock-identity { position: relative; overflow: hidden; }
    .stock-identity:after {
      content: ""; position: absolute; width: 110px; height: 110px; right: -48px; top: -55px;
      border: 1px solid rgba(124, 232, 181, .12); border-radius: 50%;
      box-shadow: 0 0 0 16px rgba(124, 232, 181, .025), 0 0 0 34px rgba(124, 232, 181, .018);
      pointer-events: none;
    }
    @media (min-width: 769px) {
      [data-testid="stSidebar"] { min-width: 255px; }
      .block-container { padding-top: 1.55rem; }
    }
    @media (max-width: 768px) {
      .block-container { padding: .65rem .75rem 2rem !important; }
      [data-testid="stMetric"] { padding: .8rem !important; border-radius: 13px; }
      [data-testid="stMetricValue"] { font-size: 1.15rem !important; }
      [data-testid="stTabs"] [role="tablist"] { gap: .15rem; overflow-x: auto; }
      [data-testid="stTabs"] button { white-space: nowrap; padding-left: .65rem !important; padding-right: .65rem !important; }
      [data-testid="stDataFrame"] { font-size: .82rem; }
      .dashboard-card { padding: 13px !important; }
      .hero-title { overflow-wrap: anywhere; }
      .stButton button, .stDownloadButton button { min-height: 2.8rem; }
    }
    @media (max-width: 420px) {
      .brand-title { font-size: 1.05rem !important; letter-spacing: .07em !important; }
      .brand-sub { font-size: .56rem !important; letter-spacing: .13em !important; }
      .hero-title { font-size: 1.8rem !important; }
      .market-name { font-size: .68rem; }
      .market-value { font-size: 1rem !important; }
    }

    

    /* V7: compact, accessible workspace navigation and resilient mobile surfaces. */
    [data-testid="stSidebar"] [role="radiogroup"] label {
      border: 1px solid transparent;
      transition: background .15s ease, border-color .15s ease;
    }
    [data-testid="stSidebar"] [role="radiogroup"] label:hover {
      background: rgba(101, 219, 163, .08);
      border-color: rgba(101, 219, 163, .2);
    }
    :focus-visible {
      outline: 2px solid #8ce9ba !important;
      outline-offset: 2px !important;
    }
    [data-testid="stMainBlockContainer"] {
      min-width: 0;
    }
    [data-testid="stPlotlyChart"], [data-testid="stDataFrame"],
    [data-testid="stTable"], [data-testid="stTabs"] {
      min-width: 0;
      max-width: 100%;
    }
    @media (max-width: 768px) {
      [data-testid="stSidebar"] [role="radiogroup"] label {
        padding: .62rem .7rem !important;
        margin-bottom: .12rem !important;
      }
      [data-testid="stSidebar"] [data-testid="stSelectbox"] {
        margin-top: .45rem;
      }
      [data-testid="stMainBlockContainer"] h1 {
        font-size: clamp(1.65rem, 7vw, 2.25rem);
        line-height: 1.12;
      }
      [data-testid="stMainBlockContainer"] h2 {
        font-size: clamp(1.25rem, 5vw, 1.65rem);
      }
      [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"] {
        gap: .65rem;
      }
      [data-testid="stMainBlockContainer"] [data-testid="stMetric"] {
        overflow-wrap: anywhere;
      }
    }
</style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------
def render_plans_page():
    """Transparent preview of the proposed Free/Pro product structure."""
    st.markdown('<p class="section-kicker">SHUBH STOCKS MEMBERSHIP</p>', unsafe_allow_html=True)
    st.title("Plans & Pricing")
    st.caption("A clear view of what is included now and what is being considered for a future Pro plan.")

    st.info(
        "Membership preview only. Shubh Stocks does not currently process subscriptions or payments. "
        "All core tools remain available while the product is being tested."
    )

    free_features = [FEATURES[key] for key in sorted(PLAN_FEATURES[FREE])]
    pro_only_keys = sorted(PLAN_FEATURES[PRO] - PLAN_FEATURES[FREE])
    pro_features = [FEATURES[key] for key in pro_only_keys]

    free_col, pro_col = st.columns(2, gap="large")
    with free_col:
        st.markdown("### Free")
        st.markdown("**₹0 · Available during the product preview**")
        st.write("For learning, exploring markets and practising research.")
        for item in free_features:
            st.markdown(f"- ✓ {item}")
        st.caption("The free plan is designed to remain useful on its own.")

    with pro_col:
        st.markdown("### Pro · Planned")
        st.markdown("**Pricing not announced**")
        st.write("For deeper research workflows and more efficient analysis.")
        for item in pro_features:
            st.markdown(f"- ◇ {item}")
        st.caption("These are proposed benefits, not active paid restrictions or guarantees.")

    st.markdown("---")
    st.subheader("What Pro is intended to add")
    comparison = pd.DataFrame([
        {"Capability": "Stock search and basic charts", "Free": "Included", "Pro": "Included"},
        {"Capability": "Explainable technical analysis", "Free": "Included", "Pro": "Included"},
        {"Capability": "Virtual paper trading", "Free": "Included", "Pro": "Included"},
        {"Capability": "News discovery", "Free": "Included", "Pro": "Included"},
        {"Capability": "Expanded news filters", "Free": "—", "Pro": "Planned"},
        {"Capability": "Expanded historical risk context", "Free": "—", "Pro": "Planned"},
        {"Capability": "Research brief and data exports", "Free": "—", "Pro": "Planned"},
        {"Capability": "Saved research workspaces", "Free": "—", "Pro": "Planned"},
    ])
    st.dataframe(comparison, hide_index=True, use_container_width=True)
    st.markdown("#### Help shape the launch")
    st.write(
        "We will choose final pricing only after testing the features, reliability and user demand. "
        "No payment details are collected on this page."
    )
    st.caption(
        "Shubh Stocks is an educational research workspace. Its indicators and news tags are informational, "
        "not personalised investment advice or predictions. Paper Trading is virtual only."
    )


# SESSION STATE
# ---------------------------------------------------------
ensure_paper_state(st.session_state)
# Apply a search submitted from the dedicated Stock Search page before sidebar widgets initialize.
pending_search = st.session_state.pop("pending_stock_search", None)
if pending_search:
    pending_market = pending_search.get("market", "India (NSE)")
    pending_key = "india" if pending_market.startswith("India") else "us"
    st.session_state["market_selection"] = pending_market
    st.session_state[f"symbol_input_{pending_key}"] = pending_search.get("query", "")
    st.session_state["stock_search_selected"] = True
# Give every fresh deployment a clear search-first landing page once.
if not st.session_state.get("workspace_v4_defaulted", False):
    st.session_state.workspace = "Stock Search"
    st.session_state.workspace_v4_defaulted = True
elif "workspace" not in st.session_state:
    st.session_state.workspace = "Stock Search"
elif st.session_state.workspace not in {"Home", "Stock Search", "Stock Analysis", "Research Workspace", "News Desk", "Paper Trading", "More tools"}:
    st.session_state.workspace = "Stock Search"


def money(value, currency):
    return f"{currency}{value:,.2f}"


@st.cache_data(ttl=3600, show_spinner=False)
def cached_resolve(symbol_or_name, market):
    return resolve_symbol(symbol_or_name, market)


@st.cache_data(ttl=900, show_spinner=False)
def cached_load(symbol, period, interval):
    return load_stock_data(symbol.strip().upper(), period, interval)


@st.cache_data(ttl=86400, show_spinner=False)
def cached_company_logo(symbol):
    return get_company_logo(symbol)

@st.cache_data(ttl=900, show_spinner=False)
def cached_market_index(ticker):
    """Fetch a real provider-sourced index snapshot; never substitute demo prices."""
    try:
        import yfinance as yf
        data = yf.Ticker(ticker).history(period="5d", interval="1d", auto_adjust=True)
        if data is None or data.empty or "Close" not in data.columns:
            return None, None
        close = pd.to_numeric(data["Close"], errors="coerce").dropna()
        if close.empty:
            return None, None
        latest_value = float(close.iloc[-1])
        previous_value = float(close.iloc[-2]) if len(close) > 1 else latest_value
        change_pct = ((latest_value / previous_value) - 1) * 100 if previous_value else 0.0
        return latest_value, change_pct
    except Exception:
        return None, None


def render_market_strip():
    """Compact live-market context. Missing provider data is shown as unavailable."""
    indices = [
        ("NIFTY 50", "^NSEI"),
        ("SENSEX", "^BSESN"),
        ("S&P 500", "^GSPC"),
    ]
    cols = st.columns(3, gap="small")
    for col, (label, ticker) in zip(cols, indices):
        value, change_pct = cached_market_index(ticker)
        with col:
            if value is None:
                st.markdown(
                    f'<div class="market-card"><div class="market-name">{label}</div><div class="market-value">—</div><div class="market-change" style="color:#91a79d">Data unavailable</div></div>',
                    unsafe_allow_html=True,
                )
            else:
                positive = change_pct >= 0
                sign = "+" if positive else ""
                color = "#68e5a6" if positive else "#ff7b89"
                st.markdown(
                    f'<div class="market-card"><div class="market-name">{label}</div><div class="market-value">{value:,.2f}</div><div class="market-change" style="color:{color}">{sign}{change_pct:.2f}% · previous close</div></div>',
                    unsafe_allow_html=True,
                )


# ---------------------------------------------------------
# SIDEBAR: NAVIGATION + DATA SETTINGS
# ---------------------------------------------------------
with st.sidebar:
    st.markdown(
        """
        <div class="brand">
          <div class="brand-mark" aria-label="Shubh Stocks rising chart mark"></div>
          <div>
            <div class="brand-title">SHUBH</div>
            <div class="brand-sub">STOCKS WORKSPACE</div>
          </div>
        </div>
        <p class="muted">ANALYZE · EXPLORE · PRACTICE</p>
        """,
        unsafe_allow_html=True,
    )
    st.markdown("---")

    page = st.radio(
        "Workspace",
        ["Home", "Stock Search", "Research Workspace", "News Desk", "Paper Trading", "More tools"],
        key="workspace",
        label_visibility="collapsed",
    )
    if page == "More tools":
        page = st.selectbox(
            "More tools",
            ["Research Workspace", "News Desk", "Risk Studio", "Tomorrow's Market Prep", "Today's Market Analyst", "Plans & Pricing", "Data & Setup"],
            key="advanced_workspace",
        )
    elif page == "Home":
        page = "Chart Playground"
    elif page == "Stock Analysis":
        page = "AI Technical Analyst"

    st.markdown("---")
    st.markdown('<p class="section-kicker">Find a stock</p>', unsafe_allow_html=True)
    market = st.selectbox(
        "Market",
        ["India (NSE)", "US (NASDAQ / NYSE)"],
        key="market_selection",
    )
    market_key = "india" if market.startswith("India") else "us"
    default_symbol = "RELIANCE.NS" if market_key == "india" else "AAPL"
    symbol = st.text_input(
        "Company name or ticker",
        value=default_symbol,
        key=f"symbol_input_{market_key}",
        placeholder="e.g. Reliance, TCS, AAPL",
        help="Search by company name or ticker. India tickers without an exchange suffix default to NSE.",
    ).strip()

    with st.expander("Advanced data settings", expanded=False):
        period = st.selectbox("History to load", ["1y", "3y", "5y", "10y"], index=3)
        interval = st.selectbox("Data interval", ["1d", "1wk", "1mo"], index=0)
        st.caption("Longer history supports context; the chart opens on a shorter visible range.")
        refresh = st.button("↻ Refresh market data", use_container_width=True)
    if "refresh" not in locals():
        refresh = False
    st.markdown("---")
    st.caption("Shubh Stocks is an educational analysis and paper-trading workspace. No real orders are placed.")


if refresh:
    cached_resolve.clear()
    cached_load.clear()
    cached_company_logo.clear()

requested_name = symbol
symbol = cached_resolve(requested_name, market)

with st.spinner(f"Loading {requested_name or 'market'} data…"):
    df, data_source, data_note = cached_load(symbol, period, interval)

if df is None or df.empty:
    if page == "Plans & Pricing":
        render_plans_page()
        st.stop()
    st.markdown(
        '<div class="brand"><div class="brand-mark" aria-label="Shubh Stocks rising chart mark"></div><div><div class="brand-title">SHUBH STOCKS</div><div class="brand-sub">YOUR MARKET WORKSPACE</div></div></div>',
        unsafe_allow_html=True,
    )
    if page == "Stock Search":
        st.title("Stock Search")
        st.caption("Search by company name or ticker. The chart will appear after valid market data loads.")
        failed_market = st.selectbox(
            "Choose market", ["India (NSE)", "US (NASDAQ / NYSE)"],
            index=0 if market.startswith("India") else 1,
            key="stock_search_market",
        )
        failed_query = st.text_input(
            "Company name or ticker", placeholder="Try Reliance, TCS, INFY, AAPL, MSFT…",
            key="stock_search_query",
        )
        if st.button("Search stock", type="primary", use_container_width=True, key="stock_search_submit"):
            if not failed_query.strip():
                st.warning("Enter a company name or ticker first.")
            else:
                st.session_state["pending_stock_search"] = {
                    "market": failed_market, "query": failed_query.strip()
                }
                st.rerun()
    st.error(data_note or "No price data was returned. Check the symbol and data-provider connection.")
    st.info("Try an exchange ticker such as RELIANCE.NS, TCS.NS, AAPL or MSFT.")
    if page == "News Desk":
        st.markdown("---")
        render_news_desk(market=market, symbol=symbol)
    st.stop()

df = add_indicators(df)
currency = "₹" if symbol.endswith((".NS", ".BO")) else ("$" if market.startswith("US") else "₹")
latest = df.iloc[-1]
previous = df.iloc[-2] if len(df) > 1 else latest
change = ((float(latest["Close"]) / float(previous["Close"])) - 1) * 100 if float(previous["Close"]) else 0
risk = calculate_risk(df)
# Annualize volatility using the selected bar frequency rather than assuming daily bars.
periods_per_year = {"1d": 252, "1wk": 52, "1mo": 12}.get(interval, 252)
bar_returns = df["Close"].pct_change().dropna()
if len(bar_returns) > 1:
    risk["volatility"] = float(bar_returns.std(ddof=1) * np.sqrt(periods_per_year) * 100)
else:
    risk["volatility"] = 0.0
summary = build_technical_summary(df)

# Update the currently selected holding's mark-to-market price.
if symbol in st.session_state.positions:
    st.session_state.positions[symbol]["last_price"] = float(latest["Close"])


# ---------------------------------------------------------
# HEADER + MARKET SNAPSHOT
# ---------------------------------------------------------
head_left, head_right = st.columns([3.4, 1])
with head_left:
    st.markdown(
        """
        <div class="brand">
          <div class="brand-mark" aria-label="Shubh Stocks rising chart mark"></div>
          <div>
            <div class="hero-title">SHUBH <span>STOCKS</span></div>
            <div class="hero-tagline">TECHNICAL INTELLIGENCE · PAPER TRADING</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.caption("Research · Analyse · Simulate  |  India equities · US equities")
    st.markdown(
        f"""
        <div class="workspace-ribbon">
          <div><div class="ribbon-label">MARKET WORKSPACE</div><div class="ribbon-value">{'INDIA · NSE / BSE' if market.startswith('India') else 'UNITED STATES · NYSE / NASDAQ'}</div></div>
          <div class="ribbon-status">{'● DEMO MODE · SYNTHETIC DATA' if data_source == 'demo' else '● PROVIDER DATA · ' + data_source.upper()}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with head_right:
    logo_url = cached_company_logo(symbol)
    if logo_url:
        st.image(logo_url, width=54)

    st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
    st.caption(f"DATA · {data_source} · {interval} bars")

st.markdown('<p class="section-kicker">Market pulse · previous close</p>', unsafe_allow_html=True)
render_market_strip()

if data_source == "demo":
    st.warning("DEMO DATA MODE — prices are synthetic and must not be used for investment decisions.")
elif data_note:
    st.caption(data_note)

if requested_name and symbol and requested_name.strip().upper().replace(" ", "") != symbol:
    st.caption(f"Company lookup matched “{requested_name}” to {symbol}.")

name_col, price_col = st.columns([1.3, 3])
with name_col:
    st.markdown(
        f'<div class="stock-identity"><div class="section-kicker">SELECTED INSTRUMENT</div><div style="font-size:1.32rem;font-weight:850;letter-spacing:.025em;color:#f0fbf5">{symbol}</div><div style="font-size:.72rem;color:#8eaaa0;margin-top:4px">PRICE & TECHNICAL OVERVIEW</div></div>',
        unsafe_allow_html=True,
    )
with price_col:
    st.markdown(
        f"<div style='text-align:right;font-size:1.85rem;font-weight:800;color:#c5ffdf'>{money(float(latest['Close']), currency)}</div>"
        f"<div style='text-align:right;color:{'#70e6a9' if change >= 0 else '#ff7888'}'>{change:+.2f}% · latest interval change</div>",
        unsafe_allow_html=True,
    )

m1, m2, m3, m4 = st.columns(4)
m1.metric("Period high", money(float(df["High"].max()), currency))
m2.metric("Period low", money(float(df["Low"].min()), currency))
m3.metric("Annualized volatility", f"{risk['volatility']:.1f}%")
# The selected interval is shown beside the snapshot to make the metric context explicit.
m4.metric("Technical bias", str(summary.get("bias", "N/A")))

st.markdown("---")


# ---------------------------------------------------------
# CHART PLAYGROUND
# ---------------------------------------------------------
def render_chart_playground(chart_data, key_prefix="main"):
    # Left: chart tools. Centre: main chart. Right: expandable analysis panels.
    tools_col, chart_col, insight_col = st.columns([0.82, 3.35, 1.18], gap="medium")

    with tools_col:
        with st.expander("Chart settings", expanded=False):
            st.markdown('<p class="section-kicker">Chart display</p>', unsafe_allow_html=True)
            chart_style = st.radio(
                "Display",
                ["Candles", "Line"],
                key=f"{key_prefix}_style",
                label_visibility="collapsed",
            )
            overlays = st.multiselect(
                "Moving averages",
                ["SMA 20", "SMA 50", "SMA 200"],
                default=["SMA 20", "SMA 50"],
                key=f"{key_prefix}_overlays",
            )
            show_volume = st.toggle("Show volume", value=True, key=f"{key_prefix}_volume")
            show_rsi = st.toggle("Show RSI panel", value=False, key=f"{key_prefix}_rsi")
            chart_range = st.selectbox(
                "Visible range",
                ["1M", "3M", "6M", "1Y", "3Y", "5Y", "All"],
                index=3,
                key=f"{key_prefix}_range",
            )
        st.caption("Zoom and pan directly on the chart.")

    range_days = {
        "1M": 31, "3M": 92, "6M": 183, "1Y": 366,
        "3Y": 1096, "5Y": 1826, "All": None,
    }[chart_range]
    visible = chart_data.copy()
    if range_days is not None and len(visible):
        cutoff = visible.index.max() - pd.Timedelta(days=range_days)
        visible = visible.loc[visible.index >= cutoff]
    if visible.empty:
        visible = chart_data.tail(100)

    rows = 1 + int(show_volume) + int(show_rsi)
    heights = [0.68]
    if show_volume:
        heights.append(0.19 if show_rsi else 0.25)
    if show_rsi:
        heights.append(0.19 if show_volume else 0.25)

    with chart_col:
        st.markdown('<p class="section-kicker">Price action</p>', unsafe_allow_html=True)
        fig = make_subplots(
            rows=rows,
            cols=1,
            shared_xaxes=True,
            vertical_spacing=0.035,
            row_heights=heights,
        )

        if chart_style == "Candles":
            fig.add_trace(
                go.Candlestick(
                    x=visible.index,
                    open=visible["Open"],
                    high=visible["High"],
                    low=visible["Low"],
                    close=visible["Close"],
                    name="Price",
                    increasing_line_color="#65e6a8",
                    decreasing_line_color="#ff7184",
                    increasing_fillcolor="#173f2c",
                    decreasing_fillcolor="#48212a",
                ),
                row=1, col=1,
            )
        else:
            fig.add_trace(
                go.Scatter(
                    x=visible.index,
                    y=visible["Close"],
                    mode="lines",
                    name="Close",
                    line=dict(color="#70efb5", width=2.3),
                ),
                row=1, col=1,
            )

        overlay_specs = [
            ("SMA 20", "SMA20", "#e9c66e"),
            ("SMA 50", "SMA50", "#70baff"),
            ("SMA 200", "SMA200", "#c19bff"),
        ]
        for label, column, line_color in overlay_specs:
            if label in overlays and column in visible.columns and visible[column].notna().any():
                fig.add_trace(
                    go.Scatter(
                        x=visible.index,
                        y=visible[column],
                        mode="lines",
                        name=label,
                        line=dict(color=line_color, width=1.35),
                    ),
                    row=1, col=1,
                )

        row = 2
        if show_volume and "Volume" in visible.columns:
            bar_colors = np.where(
                visible["Close"].fillna(0) >= visible["Open"].fillna(0),
                "#287d59",
                "#9c4050",
            )
            fig.add_trace(
                go.Bar(
                    x=visible.index,
                    y=visible["Volume"],
                    name="Volume",
                    marker_color=bar_colors,
                    opacity=0.8,
                ),
                row=row, col=1,
            )
            row += 1

        if show_rsi and "RSI14" in visible.columns:
            fig.add_trace(
                go.Scatter(
                    x=visible.index,
                    y=visible["RSI14"],
                    name="RSI 14",
                    line=dict(color="#c19bff", width=1.5),
                ),
                row=row, col=1,
            )
            fig.add_hline(y=70, line_dash="dot", line_color="#a85c68", row=row, col=1)
            fig.add_hline(y=30, line_dash="dot", line_color="#4d9b78", row=row, col=1)
            fig.update_yaxes(range=[0, 100], title_text="RSI", row=row, col=1)

        fig.update_layout(
            template="plotly_dark",
            paper_bgcolor="#070b09",
            plot_bgcolor="#0a120e",
            font_color="#dce9e1",
            height=610 if show_rsi and show_volume else 540,
            margin=dict(l=8, r=8, t=18, b=8),
            legend=dict(orientation="h", y=1.02, x=0),
            xaxis_rangeslider_visible=False,
            hovermode="x unified",
            showlegend=True,
        )
        fig.update_xaxes(showgrid=True, gridcolor="#182b20", showspikes=True, spikemode="across")
        fig.update_yaxes(showgrid=True, gridcolor="#182b20", title_text=f"Price ({currency})", row=1, col=1)
        st.plotly_chart(fig, use_container_width=True, config={"displaylogo": False, "scrollZoom": True})

        st.caption(
            f"Showing {len(visible):,} data points · {visible.index.min().strftime('%d %b %Y')} – "
            f"{visible.index.max().strftime('%d %b %Y')}"
        )

    with insight_col:
        st.markdown('<p class="section-kicker">Quick intelligence</p>', unsafe_allow_html=True)
        with st.expander("Trend snapshot", expanded=True):
            st.metric("Technical bias", str(summary.get("bias", "N/A")))
            rsi_value = latest.get("RSI14", np.nan)
            st.metric("RSI (14)", f"{rsi_value:.1f}" if pd.notna(rsi_value) else "N/A")
            macd_value = latest.get("MACD", np.nan)
            signal_value = latest.get("MACD_signal", np.nan)
            if pd.notna(macd_value) and pd.notna(signal_value):
                st.write("MACD is above signal." if macd_value > signal_value else "MACD is below signal.")
            else:
                st.write("MACD is not available for this history range.")
        with st.expander("Indicator values"):
            rows_data = []
            for label, col in [
                ("SMA 20", "SMA20"), ("SMA 50", "SMA50"),
                ("SMA 200", "SMA200"), ("MACD", "MACD"),
                ("MACD signal", "MACD_signal"),
            ]:
                value = latest.get(col, np.nan)
                rows_data.append({"Indicator": label, "Value": f"{value:,.2f}" if pd.notna(value) else "N/A"})
            st.dataframe(pd.DataFrame(rows_data), hide_index=True, use_container_width=True)
        with st.expander("Risk glance"):
            st.metric("Volatility", f"{risk['volatility']:.2f}%")
            st.metric("Maximum drawdown", f"{risk['max_drawdown']:.2f}%")
        with st.expander("What the signals mean"):
            st.write("Moving averages smooth historical prices. RSI describes recent momentum. MACD compares moving-average trends.")
            st.caption("These are historical indicators, not predictions or instructions to trade.")


# ---------------------------------------------------------
# ANALYST, RISK, PAPER TRADING
# ---------------------------------------------------------
def render_analyst():
    st.subheader("Technical analyst")
    a, b, c = st.columns(3)
    a.metric("Technical bias", str(summary.get("bias", "N/A")))
    rsi_value = latest.get("RSI14", np.nan)
    b.metric("RSI (14)", f"{rsi_value:.1f}" if pd.notna(rsi_value) else "N/A")
    macd_value = latest.get("MACD", np.nan)
    signal_value = latest.get("MACD_signal", np.nan)
    macd_label = "Above signal" if pd.notna(macd_value) and pd.notna(signal_value) and macd_value > signal_value else "Below signal"
    c.metric("MACD", macd_label)
    st.markdown("#### Evidence")
    evidence = summary.get("evidence", [])
    if evidence:
        for item in evidence:
            st.write(f"• {item}")
    else:
        st.info("The analysis module did not return evidence for this symbol.")
    st.info("This is a rule-based technical summary, not a trained predictive AI. Historical patterns do not guarantee future results.")
    st.markdown("#### Indicator snapshot")
    snap = pd.DataFrame({
        "Indicator": ["SMA 20", "SMA 50", "SMA 200", "RSI (14)", "MACD", "MACD signal"],
        "Latest value": [
            latest.get("SMA20", np.nan), latest.get("SMA50", np.nan),
            latest.get("SMA200", np.nan), latest.get("RSI14", np.nan),
            latest.get("MACD", np.nan), latest.get("MACD_signal", np.nan),
        ],
    })
    st.dataframe(snap, hide_index=True, use_container_width=True)


def render_risk():
    st.subheader("Risk studio")
    a, b, c, d = st.columns(4)
    a.metric("Annualized volatility", f"{risk['volatility']:.2f}%")
    b.metric("Maximum drawdown", f"{risk['max_drawdown']:.2f}%")
    c.metric("Best bar return", f"{risk['best_day']:.2f}%")
    d.metric("Worst bar return", f"{risk['worst_day']:.2f}%")
    st.markdown("#### Historical drawdown")
    if "Drawdown" in df.columns:
        drawdown_fig = go.Figure()
        drawdown_fig.add_trace(
            go.Scatter(
                x=df.index,
                y=df["Drawdown"] * 100,
                fill="tozeroy",
                mode="lines",
                line=dict(color="#70e6ad", width=1.5),
                name="Drawdown",
            )
        )
        drawdown_fig.update_layout(
            template="plotly_dark", paper_bgcolor="#070b09",
            plot_bgcolor="#0a120e", height=300,
            margin=dict(l=8, r=8, t=15, b=8),
        )
        drawdown_fig.update_yaxes(title_text="Drawdown (%)", gridcolor="#182b20")
        drawdown_fig.update_xaxes(gridcolor="#182b20")
        st.plotly_chart(drawdown_fig, use_container_width=True)
    st.caption(f"Risk statistics use the selected {interval} bars across the loaded history. Best/worst return refer to one bar, not necessarily one trading day. These are historical measures, not forecasts or guarantees.")


def render_paper():
    st.subheader("Paper trading")
    st.caption("A learning simulator inspired by StockSaathi's beginner-first workflow. Virtual funds only — no broker orders.")
    if st.session_state.get("paper_flash_message"):
        st.success(st.session_state.pop("paper_flash_message"))
    for saved_note in st.session_state.pop("paper_coach_notes", []):
        st.info(saved_note)
    account_code = "INR" if currency == "₹" else "USD"
    snapshot = account_snapshot(st.session_state, account_code)

    st.markdown("#### Portfolio overview")
    a, b, c, d = st.columns(4)
    a.metric("Available cash", money(snapshot["cash"], currency))
    b.metric("Invested value", money(snapshot["market_value"], currency))
    c.metric("Unrealized P/L", money(snapshot["unrealized_pnl"], currency))
    d.metric("Total portfolio", money(snapshot["portfolio_value"], currency))

    performance = paper_performance_summary(st.session_state, account_code)
    st.markdown("#### Closed practice results")
    p1, p2, p3 = st.columns(3)
    p1.metric("Realized P/L", money(performance["realized_pnl"], currency), help="Sum of recorded simulated sell results. Open-position P/L is shown separately above.")
    p2.metric("Closed sell orders", f'{performance["closed_sell_count"]:,}')
    win_rate = performance["win_rate"]
    p3.metric("Profitable sell orders", f'{win_rate:.1f}%' if win_rate is not None else "N/A", help="Share of recorded sell orders with positive realized P/L; this is not a measure of skill or a forecast.")
    st.caption("Performance is calculated from simulated sell orders only. Partial sells count as separate closes; fees, taxes and slippage are not included.")

    pnl_history = realized_pnl_history(st.session_state, account_code)
    st.markdown("#### Realized P/L journey")
    if pnl_history:
        pnl_frame = pd.DataFrame(pnl_history)
        pnl_fig = go.Figure()
        pnl_fig.add_trace(go.Scatter(
            x=pnl_frame["Close"], y=pnl_frame["Cumulative realized P/L"],
            mode="lines+markers", name="Cumulative realized P/L",
            line=dict(color="#70e6ad", width=2),
            hovertemplate="Closed sell #%{x}<br>Cumulative P/L: %{y:,.2f}<extra></extra>",
        ))
        pnl_fig.add_hline(y=0, line_dash="dot", line_color="#82918a")
        pnl_fig.update_layout(
            template="plotly_dark", paper_bgcolor="#070b09", plot_bgcolor="#0a120e",
            height=260, margin=dict(l=8, r=8, t=12, b=8),
            xaxis_title="Recorded sell order", yaxis_title=f"Realized P/L ({currency})",
            showlegend=False,
        )
        pnl_fig.update_xaxes(gridcolor="#182b20", dtick=1)
        pnl_fig.update_yaxes(gridcolor="#182b20", zeroline=False)
        st.plotly_chart(pnl_fig, use_container_width=True, config={"displaylogo": False})
        st.caption("This chart tracks realized results from simulated sells only. It excludes open-position P/L and is not a forecast.")
    else:
        st.info("Your realized P/L chart will appear after you record your first simulated sell order.")

    with st.expander("Wallet details · India and US"):
        inr = account_snapshot(st.session_state, "INR")
        usd = account_snapshot(st.session_state, "USD")
        x, y = st.columns(2)
        x.metric("India virtual cash", f"₹{inr['cash']:,.2f}")
        y.metric("US virtual cash", f"${usd['cash']:,.2f}")
        st.caption("The ₹1,00,000 starting wallet is allocated to the India account. The US account starts at $0; no automatic currency conversion is assumed.")

    st.markdown("#### Place a practice order")
    order_col, detail_col = st.columns([1, 1.15])
    with order_col:
        side = st.radio("Order type", ["Buy", "Sell"], horizontal=True, key="paper_order_side")
        qty = st.number_input("Quantity", min_value=1, max_value=1_000_000, value=1, step=1, key="paper_order_qty")
        execution_price = float(latest["Close"])
        st.write(f"Reference price: **{money(execution_price, currency)}**")
        order_total = int(qty) * execution_price
        st.caption(f"Estimated order value: {money(order_total, currency)}")
        reason = st.text_area("Why are you making this trade?", max_chars=240, placeholder="Write your own reasoning — this helps you review the decision later.", key="paper_trade_reason")
        horizon = st.selectbox("Intended holding period", ["Intraday", "A few days", "A few weeks", "A few months", "Longer term", "Not specified"], key="paper_trade_horizon")
        submit = st.button(f"Record practice {side.lower()}", type="primary", use_container_width=True)
    with detail_col:
        st.info("Orders use the latest loaded closing price as a simulated reference, not a guaranteed live fill.")
        st.markdown("**Before confirming**")
        st.write("• Check the estimated order value.\n• Keep a written reason for the decision.\n• Review position concentration.")
        st.caption("Brokerage, taxes, slippage, market impact and FX conversion are not simulated.")
        st.warning("Paper trades are currently stored in this Streamlit session. Permanent, private saving requires a database and user sign-in; it is not enabled yet.")

    if submit:
        ok, message = execute_paper_order(
            st.session_state, symbol, side, int(qty), execution_price, account_code,
            reason=reason, horizon=horizon
        )
        if ok:
            st.session_state["paper_flash_message"] = message
            st.session_state["paper_coach_notes"] = trade_reflection(
                st.session_state, symbol, side, int(qty), execution_price, account_code, reason
            )
            st.rerun()
        else:
            st.error(message)

    snapshot = account_snapshot(st.session_state, account_code)
    st.markdown("#### Open positions")
    if snapshot["positions"]:
        rows = []
        for held_symbol, pos in snapshot["positions"].items():
            last_price = float(pos.get("last_price", pos["avg_price"]))
            avg_price = float(pos["avg_price"])
            qty_held = int(pos["qty"])
            pnl = (last_price - avg_price) * qty_held
            rows.append({
                "Symbol": held_symbol, "Quantity": qty_held,
                "Average price": avg_price, "Reference price": last_price,
                "Market value": qty_held * last_price,
                "Unrealized P/L": pnl,
                "Return %": ((last_price / avg_price) - 1) * 100 if avg_price else 0,
            })
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    else:
        st.info("Your portfolio is empty. Your first practice position will appear here.")

    trades = [t for t in st.session_state.trades if t.get("Currency") == account_code]
    st.markdown("#### Trade journal")
    if trades:
        journal_df = pd.DataFrame(trades[::-1])
        st.dataframe(journal_df, hide_index=True, use_container_width=True)
        st.download_button(
            "Export this account's trade journal (CSV)",
            data=journal_df.to_csv(index=False).encode("utf-8"),
            file_name=f"shubh_stocks_{account_code.lower()}_paper_journal.csv",
            mime="text/csv",
            use_container_width=True,
        )
        reasons = [t for t in trades if t.get("Reason")]
        if reasons:
            with st.expander("Review your trade decisions"):
                for trade in reasons[:10]:
                    st.markdown(f"**{trade['Time']} · {trade['Symbol']} · {trade['Side']}**")
                    st.write(trade["Reason"])
                    st.caption(f"Holding period: {trade.get('Time horizon', 'Not specified')}")
    else:
        st.caption("Your completed practice orders and written reasoning will be collected here.")

    with st.expander("Reset paper portfolio"):
        st.warning("Resetting clears both virtual balances, open positions and the full trade journal.")
        if st.button("Confirm reset", key="confirm_reset_paper"):
            reset_paper_accounts(st.session_state)
            st.rerun()


# WORKSPACE ROUTING
# ---------------------------------------------------------

def render_stock_search():
    st.markdown('<p class="section-kicker">DISCOVER · SELECT · ANALYSE</p>', unsafe_allow_html=True)
    st.title("Stock Search")
    st.caption("Search by company name or ticker, then open its dedicated chart and practice-trading panel.")
    search_market = st.selectbox(
        "Choose market",
        ["India (NSE)", "US (NASDAQ / NYSE)"],
        index=0 if market.startswith("India") else 1,
        key="stock_search_market",
    )
    search_query = st.text_input(
        "Company name or ticker",
        value="",
        placeholder="Try Reliance, TCS, INFY, AAPL, MSFT…",
        key="stock_search_query",
    )
    if st.button("Search stock", type="primary", use_container_width=True, key="stock_search_submit"):
        if not search_query.strip():
            st.warning("Enter a company name or ticker first.")
        else:
            st.session_state["pending_stock_search"] = {
                "market": search_market, "query": search_query.strip()
            }
            st.rerun()

    # Keep the first screen focused: do not show a default stock chart before a search.
    if not st.session_state.get("stock_search_selected", False):
        st.markdown("---")
        st.markdown("### Start with a stock")
        st.info("Search a company name or ticker above. Its chart, technical indicators and paper-trading controls will appear here.")
        st.caption("Examples: Reliance Industries · TCS · Infosys · Apple · Microsoft")
        return

    st.markdown("---")
    st.markdown("### Selected stock")
    st.markdown(
        f'<div class="stock-identity"><div class="section-kicker">CURRENTLY OPEN</div>'
        f'<div style="font-size:1.3rem;font-weight:850;color:#f0fbf5">{symbol}</div>'
        f'<div style="font-size:.76rem;color:#8eaaa0;margin-top:4px">Latest available price · {data_source}</div></div>',
        unsafe_allow_html=True,
    )
    st.metric("Latest reference price", money(float(latest["Close"]), currency), f"{change:+.2f}%")
    render_chart_playground(df, key_prefix="stock_search_chart")

    st.markdown("### Technical snapshot")
    snap_cols = st.columns(4)
    for col, (label, key) in zip(snap_cols, [
        ("RSI (14)", "RSI14"), ("SMA 20", "SMA20"),
        ("SMA 50", "SMA50"), ("MACD", "MACD")
    ]):
        val = latest.get(key, np.nan)
        col.metric(label, f"{float(val):,.2f}" if pd.notna(val) else "—")
    with st.expander("Risk overview"):
        st.metric("Annualized volatility", f"{risk['volatility']:.1f}%")
        st.metric("Maximum drawdown", f"{risk['max_drawdown']:.1f}%")
        st.caption("Historical risk measures describe the selected data period; they are not forecasts.")

    st.markdown("### Paper trade this stock")
    st.caption("Virtual funds only. These buttons do not send orders to a broker.")
    left, right = st.columns(2)
    with left:
        order_qty = st.number_input("Quantity", min_value=1, max_value=1_000_000, value=1, step=1, key="search_order_qty")
        order_reason = st.text_input("Reason for practice trade", max_chars=180, key="search_order_reason")
        order_horizon = st.selectbox("Holding period", ["Intraday", "A few days", "A few weeks", "A few months", "Longer term"], key="search_order_horizon")
    with right:
        order_value = int(order_qty) * float(latest["Close"])
        st.metric("Estimated order value", money(order_value, currency))
        st.caption("Uses the latest loaded closing price as a simulated reference.")
        st.warning("Check the virtual cash and quantity before recording a practice order.")
    buy_col, sell_col = st.columns(2)
    account_code = "INR" if currency == "₹" else "USD"
    for col, side in ((buy_col, "Buy"), (sell_col, "Sell")):
        with col:
            if st.button(f"{side.upper()} · PAPER", type="primary" if side == "Buy" else "secondary",
                         use_container_width=True, key=f"search_{side.lower()}_paper"):
                ok, message = execute_paper_order(
                    st.session_state, symbol, side, int(order_qty), float(latest["Close"]),
                    account_code, reason=order_reason, horizon=order_horizon
                )
                if ok:
                    st.session_state["paper_flash_message"] = message
                    st.session_state["paper_coach_notes"] = trade_reflection(
                        st.session_state, symbol, side, int(order_qty),
                        float(latest["Close"]), account_code, order_reason
                    )
                    st.success(message)
                else:
                    st.error(message)
    st.caption("Your practice orders are recorded in the Paper Trading journal for this session.")


def render_home_summary():
    """Three compact dashboard cards beneath the main chart."""
    st.markdown("---")
    tech_col, insight_col, paper_col = st.columns([1.05, 1.05, 1.0], gap="medium")

    with tech_col:
        st.markdown('<div class="dashboard-card"><div class="dashboard-card-kicker">TECHNICAL SUMMARY</div><div class="dashboard-card-title">Indicator snapshot</div></div>', unsafe_allow_html=True)
        values = []
        for label, key in [("SMA 20", "SMA20"), ("SMA 50", "SMA50"), ("SMA 200", "SMA200"), ("RSI (14)", "RSI14"), ("MACD", "MACD")]:
            value = latest.get(key, np.nan)
            values.append({"Indicator": label, "Latest": f"{value:,.2f}" if pd.notna(value) else "—"})
        st.dataframe(pd.DataFrame(values), hide_index=True, use_container_width=True, height=210)
        st.button("Open full analysis →", key="home_open_analysis", use_container_width=True,
                  on_click=lambda: st.session_state.update({"workspace": "Stock Analysis"}))

    with insight_col:
        st.markdown('<div class="dashboard-card"><div class="dashboard-card-kicker">KEY INSIGHTS</div><div class="dashboard-card-title">What the indicators show</div></div>', unsafe_allow_html=True)
        evidence = summary.get("evidence", [])[:4]
        if evidence:
            for item in evidence:
                st.markdown(f'<div class="dashboard-card-copy">🟢 {item}</div><div class="dashboard-divider"></div>', unsafe_allow_html=True)
        else:
            st.caption("More historical data is needed to build an indicator summary.")
        st.caption("Historical signals describe past data; they are not predictions.")

    with paper_col:
        account_code = "INR" if currency == "₹" else "USD"
        snapshot = account_snapshot(st.session_state, account_code)
        symbol_cash = "₹" if account_code == "INR" else "$"
        st.markdown('<div class="dashboard-card"><div class="dashboard-card-kicker">PAPER TRADING</div><div class="dashboard-card-title">Virtual portfolio</div></div>', unsafe_allow_html=True)
        st.caption("Virtual cash")
        st.markdown(f'<div class="dashboard-number">{symbol_cash}{snapshot["cash"]:,.2f}</div>', unsafe_allow_html=True)
        st.markdown('<div class="dashboard-divider"></div>', unsafe_allow_html=True)
        p1, p2 = st.columns(2)
        p1.metric("Open positions", snapshot["position_count"])
        p2.metric("Unrealized P/L", f'{symbol_cash}{snapshot["unrealized_pnl"]:,.2f}')
        st.button("Open paper trading →", key="home_open_paper", type="primary", use_container_width=True,
                  on_click=lambda: st.session_state.update({"workspace": "Paper Trading"}))


if page == "Stock Search":
    render_stock_search()
elif page == "Chart Playground":
    render_chart_playground(df)
    render_home_summary()
elif page == "AI Technical Analyst":
    render_analyst()
    st.markdown("---")
    st.markdown("#### Price context")
    render_chart_playground(df.tail(min(len(df), 750)), key_prefix="analyst")
elif page == "Research Workspace":
    render_research_workspace(symbol=symbol, market=market, data_source=data_source, data_note=data_note, interval=interval, data=df, latest=latest, change_pct=change, risk=risk, summary=summary, currency=currency)
elif page == "News Desk":
    render_news_desk(market=market, symbol=symbol)
elif page == "Risk Studio":
    render_risk()
elif page == "Tomorrow's Market Prep":
    render_tomorrow_prep(df, symbol, currency=currency, market=market, data_source=data_source)
elif page == "Today's Market Analyst":
    render_today_analyst(symbol, currency=currency)
elif page == "Paper Trading":
    render_paper()
elif page == "Plans & Pricing":
    render_plans_page()
elif page == "Data & Setup":
    st.subheader("Data coverage & setup")
    st.write(
        "Historical prices are retrieved through Yahoo Finance via yfinance. "
        "This is a third-party source, not an exchange-certified or guaranteed live feed."
    )
    st.markdown("#### Current data snapshot")
    d1, d2, d3 = st.columns(3)
    d1.metric("Resolved ticker", symbol)
    d2.metric("Loaded bars", f"{len(df):,}")
    d3.metric("Source interval", interval)
    st.caption(
        f"Loaded range: {df.index.min().strftime('%d %b %Y')} to "
        f"{df.index.max().strftime('%d %b %Y')} · Requested history: {period}"
    )
    if data_note:
        st.info(data_note)
    st.markdown("#### Example symbols")
    st.code("India: RELIANCE.NS, TCS.NS, INFY.NS\\nUS: AAPL, MSFT, NVDA", language="text")
    st.markdown("#### Included capabilities")
    st.write(
        "- Company-name/ticker resolution through provider search.\\n"
        "- Historical line and candlestick charts with SMA, RSI, MACD and volume.\\n"
        "- Risk statistics with interval-aware annualized volatility.\\n"
        "- Intraday indicators and session VWAP when provider data is available.\\n"
        "- Separate INR and USD virtual paper accounts with order validation.\\n"
        "- Automated unit tests for indicator edge cases and paper-order accounting."
    )
    st.warning(
        "The technical analyst is a transparent rule-based summary, not a trained predictive AI. "
        "The next-session estimate is statistical and uncertain. Nothing here is investment advice."
    )
    st.markdown("#### Known limitations")
    st.write(
        "- Provider data can be delayed, missing, revised or subject to changing terms.\\n"
        "- Paper trades live only in the current Streamlit session and may reset.\\n"
        "- No real broker orders, currency conversion, fees, taxes, slippage or market impact are modeled.\\n"
        "- Historical tests do not guarantee future accuracy or profitability."
    )
