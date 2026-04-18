# 🧠 AI Market Intelligence

> **Production-grade news intelligence backend** — FastAPI · MongoDB Atlas · NLP Pipeline · REST API

[![FastAPI](https://img.shields.io/badge/FastAPI-0.111-009688?logo=fastapi)](https://fastapi.tiangolo.com)
[![MongoDB](https://img.shields.io/badge/MongoDB-Atlas-47A248?logo=mongodb)](https://www.mongodb.com/atlas)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python)](https://python.org)

---

## 🏗️ Architecture

```
News API (External)
      ↓
Data Ingestion Service   ← POST /api/v1/ingest
      ↓
MongoDB: raw_data        ← cleaned, deduplicated articles
      ↓
Data Processing Engine   ← NLTK + TextBlob NLP pipeline
      ↓
MongoDB: processed_data  ← keywords, sentiment, trend_score
      ↓
Analytics Engine         ← MongoDB aggregation pipelines
      ↓
FastAPI Backend          ← REST API (/api/v1/)  
      ↓
Public Deployment        ← Render + MongoDB Atlas
```

---

## 📁 Project Structure

```
app/
├── api/
│   └── v1/
│       ├── ingest.py       # POST /ingest
│       ├── trends.py       # GET  /trends
│       ├── search.py       # GET  /search
│       ├── insights.py     # GET  /insights
│       ├── analytics.py    # GET  /analytics/summary
│       └── router.py       # Assembles all routes
├── config/
│   └── settings.py         # Pydantic-settings env loader
├── database/
│   └── mongodb.py          # Motor client + index creation
├── models/
│   ├── raw_article.py      # Pydantic model: raw_data
│   ├── processed_article.py # Pydantic model: processed_data
│   └── responses.py        # Standardized response envelopes
├── services/
│   ├── ingestion_service.py # News API → raw_data
│   ├── processing_service.py # NLP pipeline → processed_data
│   └── analytics_service.py # Aggregation + search logic
├── utils/
│   ├── cache.py            # In-memory TTL cache
│   ├── logger.py           # Structured logging
│   └── text_cleaner.py     # HTML clean + normalization
└── main.py                 # FastAPI app + lifespan + scheduler
```

---

## 🔌 API Endpoints

All endpoints are versioned under `/api/v1/`.

### `POST /api/v1/ingest`
Triggers the full pipeline (ingestion → processing). Non-blocking background task.

**Response:**
```json
{
  "status": "success",
  "data": {
    "message": "Ingestion pipeline triggered successfully.",
    "note": "Check /api/v1/ingest/status for results."
  }
}
```

### `GET /api/v1/ingest/status`
Returns the result of the last ingestion run.

```json
{
  "status": "success",
  "data": {
    "total_fetched": 420,
    "stored": 387,
    "duplicates_removed": 33,
    "articles_processed": 387,
    "processing_time_seconds": 12.4,
    "status": "completed"
  }
}
```

### `GET /api/v1/trends?days=7&limit=10&category=technology`

| Param | Type | Default | Description |
|-------|------|---------|-------------|
| `days` | int | 7 | Look-back window (1–30) |
| `limit` | int | 10 | Max keywords to return (1–50) |
| `category` | str | all | Filter by category |

```json
{
  "status": "success",
  "data": {
    "days": 7,
    "category": "technology",
    "trends": [
      { "keyword": "ai", "frequency": 142, "avg_trend_score": 0.8723 },
      { "keyword": "openai", "frequency": 98, "avg_trend_score": 0.7891 }
    ]
  }
}
```

### `GET /api/v1/search?q=AI&page=1&page_size=10`

| Param | Type | Default | Description |
|-------|------|---------|-------------|
| `q` | str | — | Search query (required) |
| `page` | int | 1 | Page number |
| `page_size` | int | 10 | Results per page (max 100) |

```json
{
  "status": "success",
  "page": 1,
  "page_size": 10,
  "total": 234,
  "data": [...]
}
```

### `GET /api/v1/insights`
```json
{
  "status": "success",
  "data": {
    "total_articles": 1243,
    "sentiment_distribution": {
      "positive": 42.1,
      "neutral": 38.7,
      "negative": 19.2
    },
    "avg_sentiment_score": 0.0821,
    "most_positive_keyword": "breakthrough",
    "most_negative_keyword": "crisis",
    "top_category": "technology"
  }
}
```

### `GET /api/v1/analytics/summary`
```json
{
  "status": "success",
  "data": {
    "total_articles": 1243,
    "articles_last_24h": 87,
    "articles_this_week": 543,
    "weekly_growth_pct": 12.4,
    "avg_daily_articles": 77.6,
    "most_active_category": "technology",
    "articles_per_day": [
      { "date": "2024-04-12", "count": 68 },
      { "date": "2024-04-13", "count": 94 }
    ]
  }
}
```

---

## ❌ Error Response Format

All errors return a consistent envelope:
```json
{
  "status": "error",
  "code": 404,
  "message": "Resource not found."
}
```

---

## 📊 Index Strategy

### `raw_data` collection
| Index | Type | Purpose |
|-------|------|---------|
| `url` | Unique | Deduplicate articles |
| `published_at` | Descending | Date range queries |
| `category` | Ascending | Category filtering |

### `processed_data` collection
| Index | Type | Purpose |
|-------|------|---------|
| `url` | Unique | Upsert deduplication |
| `published_at` | Descending | Time-series queries |
| `trend_score` | Descending | Top trending sort |
| `sentiment` | Ascending | Sentiment filtering |
| `title + keywords` | Text | Full-text search |

---

## 🔢 Trend Score Algorithm

```
Trend Score = keyword_density × recency_weight × source_weight × sentiment_boost
```

| Factor | Formula |
|--------|---------|
| `keyword_density` | `len(keywords) / 10` (normalized 0–1) |
| `recency_weight` | Last 6h=1.0, 24h=0.7, 7d=0.3, older=0.1 |
| `source_weight` | Reuters/BBC=1.3, Bloomberg=1.2, default=0.9 |
| `sentiment_boost` | `1.0 + abs(sentiment_score) × 0.2` |

---

## 🚀 Local Development & Testing Guide

Follow these step-by-step instructions to run the AI Market Intelligence system on your local machine and test its endpoints.

### Step 1: Environment Setup
1. **Open your terminal** and navigate to the project directory:
   ```powershell
   cd "c:\Users\CITY COMPUTER HYD\Downloads\Ai Market Project Assignment"
   ```
2. **Create a virtual environment** (this isolates project dependencies):
   ```powershell
   python -m venv .venv
   ```
   *(If `python` is not recognized, try `py -m venv .venv` or `python3 -m venv .venv`)*
3. **Activate the virtual environment**:
   ```powershell
   .venv\Scripts\activate
   ```
4. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```

### Step 2: Start the Application
1. **Run the local development server** using Uvicorn:
   ```powershell
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```
   *Note: On the first run, the app will automatically connect to MongoDB and download the necessary NLTK language datasets in the background.*

### Step 3: Test the API Locally
1. **Open the Interactive API Docs (Swagger UI)** in your browser:
   👉 **http://localhost:8000/docs**
2. **Trigger Data Ingestion**:
   - Scroll down to the `POST /api/v1/ingest` endpoint.
   - Click **"Try it out"**, then click **"Execute"**.
   - This starts the background process to fetch news from the News API, perform NLP processing, and save everything to your MongoDB Atlas cluster.
3. **Check Ingestion Status**:
   - Go to the `GET /api/v1/ingest/status` endpoint.
   - Click **"Try it out"** and **"Execute"** to see if the ingestion has finished.
4. **Test the Analytics**:
   Once ingestion is complete, test the other endpoints:
   - `GET /api/v1/trends`: See the top trending keywords.
   - `GET /api/v1/insights`: View the sentiment distribution.
   - `GET /api/v1/analytics/summary`: Check the time-series summary.
   - `GET /api/v1/search`: Enter a query like `AI` to test the full-text MongoDB search.

---

## ☁️ Deployment (Render)

1. Push code to GitHub (ensure `.env` is in `.gitignore`)
2. Create a new **Web Service** on [render.com](https://render.com)
3. Connect your GitHub repo
4. Set environment variables in Render dashboard:
   - `NEWS_API_KEY`
   - `MONGODB_URI`
   - `DATABASE_NAME=ai_market_intelligence`
5. Build command: `pip install -r requirements.txt`
6. Start command: `gunicorn -w 4 -k uvicorn.workers.UvicornWorker app.main:app --bind 0.0.0.0:$PORT --timeout 120`

---

## 🔒 Security

- All secrets stored in `.env` (never committed to git)
- `.gitignore` excludes `.env` and virtual environments
- MongoDB Atlas network access should be restricted to Render's IP range in production
