"""Love Live! series official YouTube channel — EDA dashboard (Streamlit).

Run:
    pip install -r requirements.txt
    streamlit run app.py
Data: data/lovelive_series_videos.csv
"""
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Love Live! YouTube 影片 EDA", page_icon="🎵", layout="wide")

BASE = Path(__file__).resolve().parent
CANDIDATES = [BASE.parent / "data" / "lovelive_series_videos.csv",
              BASE / "data" / "lovelive_series_videos.csv",
              BASE.parent / "output" / "lovelive_series_videos.csv"]

SERIES_RULES = {
    "μ's": r"[μµ]'?s|μ’s|Printemps|BiBi|lily white",
    "Aqours": r"Aqours|サンシャイン|Guilty Kiss|AZALEA|CYaRon",
    "虹ヶ咲": r"虹ヶ咲|Nijigasaki|A・ZU・NA|DiverDiva|QU4RTZ|R3BIRTH",
    "Liella!": r"Liella|スーパースター|CatChu|KALEIDOSCOPE|5yncri5e",
    "蓮ノ空": r"蓮ノ空|Hasunosora|スリーズブーケ|DOLLCHESTRA|みらくらぱーく|Edel Note",
    "イキヅライブ": r"イキヅライブ|いきづらい部|IKIZULIVE",
}
CONTENT_RULES = {
    "MV／Music Video": r"\bMV\b|Music Video|3DMV|アニメーションMV|リリックビデオ",
    "PV／予告／告知": r"\bPV\b|予告|告知|特報|ティザー",
    "試聴": r"試聴",
    "ラジオ": r"ラジオ|Radio|放課後",
    "ライブ映像": r"LIVE映像|ライブ映像|Live Movie|ライブダイジェスト",
    "CM": r"\bCM\b|ＣＭ",
    "ダンス／振付": r"ダンス|Dance|振付|踊ってみた",
    "ゲーム": r"スクフェス|スクスタ|リンクラ|Link！Like|ゲーム",
}


@st.cache_data(show_spinner=False)
def load_data() -> pd.DataFrame:
    path = next((p for p in CANDIDATES if p.exists()), None)
    if path is None:
        st.error("找不到 data/lovelive_series_videos.csv，請先放入 CSV。")
        st.stop()
    df = pd.read_csv(path, dtype={"video_id": str, "title": str, "url": str})
    df["publish_date"] = pd.to_datetime(df["publish_date"], errors="coerce")
    for c in ["duration_sec", "views", "likes", "comments"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    ref = df["publish_date"].max()
    df["age_days"] = (ref - df["publish_date"]).dt.days.clip(lower=1)
    df["views_per_day"] = df["views"] / df["age_days"]
    df["like_rate_pct"] = np.where(df["views"] > 0, df["likes"] / df["views"] * 100, np.nan)
    df["comment_rate_pct"] = np.where(df["views"] > 0, df["comments"] / df["views"] * 100, np.nan)
    df["duration_min"] = df["duration_sec"] / 60
    df["year"] = df["publish_date"].dt.year
    df["month"] = df["publish_date"].dt.to_period("M").dt.to_timestamp()
    df["weekday"] = df["publish_date"].dt.day_name()
    df["title_len"] = df["title"].fillna("").str.len()
    bins = [-1, 60, 120, 180, 300, 600, 1200, 1800, 3600, 10**9]
    labels = ["≤1分", "1–2分", "2–3分", "3–5分", "5–10分", "10–20分", "20–30分", "30–60分", ">60分"]
    df["duration_bin"] = pd.cut(df["duration_sec"], bins=bins, labels=labels)
    return df.sort_values("publish_date", ascending=False)


def group_table(df: pd.DataFrame, rules: dict) -> pd.DataFrame:
    rows = []
    for name, pat in rules.items():
        g = df[df["title"].fillna("").str.contains(pat, case=False, regex=True, na=False)]
        rows.append({
            "群組": name, "支數": len(g),
            "總觀看": int(g["views"].sum(skipna=True)),
            "中位觀看": g["views"].median(),
            "中位觀看/天": g["views_per_day"].median(),
            "中位按讚率%": g["like_rate_pct"].median(),
            "中位留言率%": g["comment_rate_pct"].median(),
            "中位時長(秒)": g["duration_sec"].median(),
        })
    return pd.DataFrame(rows).sort_values("支數", ascending=False)


df_all = load_data()

st.title("🎵 Love Live! 系列官方 YouTube 頻道影片 EDA")
st.caption("來源：@lovelive_series「影片」分頁（不含 Shorts／直播）｜觀看、按讚、留言為擷取當下累計值｜系列／內容分類為標題關鍵字多標籤啟發式")

# ---- Sidebar filters ----
st.sidebar.header("篩選")
dmin, dmax = df_all["publish_date"].min().date(), df_all["publish_date"].max().date()
date_range = st.sidebar.date_input("發布日期", value=(dmin, dmax), min_value=dmin, max_value=dmax)
keyword = st.sidebar.text_input("標題關鍵字（可留空）", "")
series_sel = st.sidebar.multiselect("系列關鍵字群組", list(SERIES_RULES))
content_sel = st.sidebar.multiselect("內容類型關鍵字群組", list(CONTENT_RULES))
dur_max_min = int(np.ceil(df_all["duration_min"].max()))
dur_range = st.sidebar.slider("時長（分鐘）", 0, dur_max_min, (0, dur_max_min))
min_views = st.sidebar.number_input("最低觀看數", min_value=0, value=0, step=10000)
log_scale = st.sidebar.toggle("圖表使用 log 尺度", value=True)

df = df_all.copy()
if len(date_range) == 2:
    df = df[(df["publish_date"].dt.date >= date_range[0]) & (df["publish_date"].dt.date <= date_range[1])]
if keyword.strip():
    df = df[df["title"].fillna("").str.contains(keyword.strip(), case=False, regex=False)]
for name in series_sel:
    df = df[df["title"].fillna("").str.contains(SERIES_RULES[name], case=False, regex=True, na=False)]
for name in content_sel:
    df = df[df["title"].fillna("").str.contains(CONTENT_RULES[name], case=False, regex=True, na=False)]
df = df[(df["duration_min"] >= dur_range[0]) & (df["duration_min"] <= dur_range[1])]
df = df[df["views"].fillna(0) >= min_views]

if df.empty:
    st.warning("目前篩選條件下沒有影片，請放寬條件。")
    st.stop()

# ---- KPI ----
k = st.columns(6)
k[0].metric("影片數", f"{len(df):,}", f"全體 {len(df_all):,}")
k[1].metric("總觀看", f"{int(df['views'].sum(skipna=True)):,}")
k[2].metric("中位觀看", f"{df['views'].median():,.0f}")
k[3].metric("中位按讚率", f"{df['like_rate_pct'].median():.2f}%")
k[4].metric("中位留言率", f"{df['comment_rate_pct'].median():.3f}%")
k[5].metric("中位時長", f"{df['duration_sec'].median()/60:.1f} 分")

tab1, tab2, tab3, tab4, tab5 = st.tabs(["📊 分布與趨勢", "⏱ 時長與互動", "🏷 分組比較", "🏆 排行榜", "🗂 資料表"])

with tab1:
    c1, c2 = st.columns(2)
    with c1:
        fig = px.histogram(df, x="views", nbins=60, title="觀看數分布（右偏；log 檢視）",
                           labels={"views": "views"})
        if log_scale:
            fig.update_xaxes(type="log")
        st.plotly_chart(fig, use_container_width=True)
    with c2:
        fig = px.histogram(df, x="duration_min", nbins=60, title="時長分布（分鐘）",
                           labels={"duration_min": "duration (min)"})
        if log_scale:
            fig.update_xaxes(type="log")
        st.plotly_chart(fig, use_container_width=True)

    monthly = df.groupby("month").agg(支數=("video_id", "count"), 總觀看=("views", "sum"),
                                      中位觀看=("views", "median")).reset_index()
    fig = px.bar(monthly, x="month", y="支數", title="每月發布支數")
    st.plotly_chart(fig, use_container_width=True)
    fig = px.line(monthly, x="month", y=["總觀看", "中位觀看"], markers=True,
                  title="每月總觀看與中位觀看（累計值，有年齡混雜）")
    if log_scale:
        fig.update_yaxes(type="log")
    st.plotly_chart(fig, use_container_width=True)

    yearly = df.groupby("year").agg(支數=("video_id", "count"), 總觀看=("views", "sum"),
                                    中位觀看=("views", "median"), 中位觀看_天=("views_per_day", "median"),
                                    中位按讚率=("like_rate_pct", "median")).reset_index()
    st.subheader("年度彙總")
    st.dataframe(yearly, use_container_width=True, hide_index=True)

    st.subheader("描述統計")
    desc = df[["duration_sec", "views", "likes", "comments", "views_per_day",
               "like_rate_pct", "comment_rate_pct", "title_len"]].describe(
        percentiles=[.05, .25, .5, .75, .95, .99]).T
    st.dataframe(desc, use_container_width=True)
    st.caption(f"缺失值：{df[['publish_date','duration_sec','views','likes','comments']].isna().sum().to_dict()}｜重複 video_id：{int(df['video_id'].duplicated().sum())}")

with tab2:
    fig = px.scatter(df, x="duration_min", y="views", color="like_rate_pct",
                     hover_name="title", hover_data=["publish_date", "likes", "comments", "url"],
                     title="時長 × 觀看（顏色＝按讚率%）",
                     labels={"duration_min": "duration (min)", "views": "views"})
    if log_scale:
        fig.update_xaxes(type="log"); fig.update_yaxes(type="log")
    st.plotly_chart(fig, use_container_width=True)

    bins_df = df.groupby("duration_bin", observed=False).agg(
        支數=("video_id", "count"), 中位觀看=("views", "median"),
        中位觀看_天=("views_per_day", "median"), 中位按讚率=("like_rate_pct", "median"),
        中位留言率=("comment_rate_pct", "median")).reset_index()
    st.subheader("時長區間")
    st.dataframe(bins_df, use_container_width=True, hide_index=True)
    fig = px.bar(bins_df, x="duration_bin", y="中位觀看_天", title="各時長區間中位觀看/天")
    st.plotly_chart(fig, use_container_width=True)

    num = df[["duration_sec", "views", "likes", "comments", "views_per_day",
              "like_rate_pct", "comment_rate_pct", "title_len", "age_days"]]
    method = st.radio("相關係數", ["spearman", "pearson"], horizontal=True,
                      help="右偏分布優先看 Spearman；Pearson 建議先 log1p。")
    corr = np.log1p(num.clip(lower=0)).corr(method=method) if method == "pearson" else num.corr(method=method)
    fig = px.imshow(corr, text_auto=".2f", color_continuous_scale="RdBu_r", zmin=-1, zmax=1,
                    title=f"相關矩陣（{method}{'，log1p' if method=='pearson' else ''}）")
    st.plotly_chart(fig, use_container_width=True)
    st.caption("相關不代表因果。views_per_day 為粗略年齡校正（假設均勻累積），不等同近期熱度。")

    order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    wd = df.groupby("weekday").agg(支數=("video_id", "count"), 中位觀看_天=("views_per_day", "median")).reindex(order).reset_index()
    fig = px.bar(wd, x="weekday", y="支數", title="發布星期分布")
    st.plotly_chart(fig, use_container_width=True)

with tab3:
    st.subheader("系列關鍵字群組（多標籤，可重複計入）")
    s = group_table(df, SERIES_RULES)
    st.dataframe(s, use_container_width=True, hide_index=True)
    st.plotly_chart(px.bar(s, x="群組", y="中位觀看_天", title="系列群組中位觀看/天"), use_container_width=True)
    st.subheader("內容類型關鍵字群組（多標籤）")
    c = group_table(df, CONTENT_RULES)
    st.dataframe(c, use_container_width=True, hide_index=True)
    st.plotly_chart(px.bar(c, x="群組", y="中位觀看_天", title="內容類型中位觀看/天"), use_container_width=True)

with tab4:
    metric = st.selectbox("排行指標", ["views", "views_per_day", "likes", "comments",
                                        "like_rate_pct", "comment_rate_pct"])
    min_v = st.number_input("排行最低觀看門檻（避免小樣本比率失真）", min_value=0, value=100000, step=10000)
    top = df[df["views"].fillna(0) >= min_v].nlargest(30, metric)[
        ["title", "publish_date", "duration_sec", "views", "likes", "comments",
         "views_per_day", "like_rate_pct", "comment_rate_pct", "url"]]
    st.dataframe(top, use_container_width=True, hide_index=True,
                 column_config={"url": st.column_config.LinkColumn("YouTube")})
    fig = px.bar(top.head(15).iloc[::-1], x=metric, y="title", orientation="h", title=f"Top 15：{metric}")
    fig.update_layout(height=560, yaxis_title="")
    st.plotly_chart(fig, use_container_width=True)

with tab5:
    show = df[["video_id", "title", "publish_date", "duration_sec", "views", "likes",
               "comments", "views_per_day", "like_rate_pct", "comment_rate_pct", "url"]]
    st.dataframe(show, use_container_width=True, hide_index=True,
                 column_config={"url": st.column_config.LinkColumn("YouTube")})
    st.download_button("下載目前篩選結果 CSV",
                       show.to_csv(index=False).encode("utf-8-sig"),
                       file_name="lovelive_filtered.csv", mime="text/csv")

st.caption("方法說明：原始分布高度右偏，彙總以中位數為主；跨年份比較總觀看有累計時間混雜，請同時看 views_per_day。")
