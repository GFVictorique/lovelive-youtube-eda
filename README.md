# Love Live! 系列官方 YouTube 頻道影片 EDA

公開長影片（不含 Shorts／直播）資料蒐集、探索性數據分析（EDA）、
Streamlit 互動系統與 PWA 儀表板。

**固定連結（GitHub Pages）：https://gfvictorique.github.io/lovelive-youtube-eda/**

## 內容

| 路徑 | 說明 |
|---|---|
| `index.html` / `app.js` / `styles.css` | PWA 互動儀表板（篩選、圖表、排行、資料表、CSV 下載） |
| `manifest.webmanifest` / `sw.js` / `icons/` | PWA 安裝與離線快取 |
| `data/lovelive_series_videos.csv` | 影片清單：`video_id,title,publish_date,duration_sec,views,likes,comments,url` |
| `data/eda_summary.json` | EDA 彙總（分布、相關、集中度、年度、時長區間、分組、Top） |
| `docs/eda_report.md` | EDA 報告 |
| `streamlit/` | Streamlit 版互動分析系統 |
| `scripts/` | 蒐集、CSV/EDA 產出、PWA 圖示產生腳本 |
| `.github/workflows/pages.yml` | push 到 `main` 自動部署 GitHub Pages |

## 本機預覽 PWA

```bash
python3 -m http.server 8000
# 開 http://localhost:8000 （PNG 圖示由部署流程產生；本機可先跑 python3 scripts/make_icons.py icons）
```

## Streamlit

```bash
cd streamlit
pip install -r requirements.txt
streamlit run app.py
```

## 資料與方法

- 來源：[@lovelive_series](https://www.youtube.com/@lovelive_series/videos)「影片」分頁公開長影片。
- 觀看／按讚／留言為擷取當下累計值；跨年份比較有累計時間混雜，另提供觀看/天粗略年齡校正。
- 分布高度右偏，彙總以中位數、Spearman 與 log 尺度為主。
- 系列／內容分類為標題關鍵字多標籤啟發式，未命中不代表不屬於該群組。
- 抓不到的欄位留空，不猜測；數字皆為整數。
