# 🔍 AI Search Engine

A **production-grade, enterprise-level AI-powered search engine backend** combining BM25 full-text search, semantic vector search, and RAG-based AI answers — inspired by Google, Bing, Brave, Perplexity, and You.com.

---

## 🏗️ Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                          FastAPI (API Layer)                     │
│  /api/search  /api/auth  /api/crawl  /api/index  /api/admin    │
└────────────────────────────┬────────────────────────────────────┘
                             │
        ┌────────────────────┼────────────────────┐
        │                   │                     │
┌───────▼──────┐   ┌────────▼────────┐   ┌───────▼──────┐
│  Search Svc  │   │  Indexing Svc   │   │  Crawler Svc │
│  BM25+Vector │   │  OpenSearch     │   │  HTTPX+PW    │
│  RAG (GPT)   │   │  Embeddings     │   │  Robots.txt  │
└───────┬──────┘   └────────┬────────┘   └───────┬──────┘
        │                   │                     │
┌───────▼───────────────────▼─────────────────────▼──────┐
│                    Infrastructure                        │
│  PostgreSQL  │  OpenSearch  │  Redis  │  RabbitMQ       │
│  SQLAlchemy  │  knn_vector  │  Cache  │  Celery Workers │
└────────────────────────────────────────────────────────-┘
```

## ✨ Features

| Category | Features |
|---|---|
| **Search** | BM25, vector (knn), hybrid search; web, news, image, video modes; operators: `site:`, `"phrase"`, `-exclude` |
| **AI** | RAG answers with citations; follow-up questions; summarisation; entity extraction |
| **Crawling** | Async HTTPX + Playwright; robots.txt; rate limiting; proxy rotation; BFS domain crawl |
| **Indexing** | Bulk & real-time indexing; embedding pipeline; incremental updates; full reindex |
| **Ranking** | BM25 + PageRank + freshness + CTR + domain authority + quality score |
| **Auth** | JWT (access + refresh), bcrypt, API keys, audit logs |
| **Analytics** | Search history, click tracking, trending queries, daily aggregations |
| **Monitoring** | Prometheus metrics, Grafana dashboards, OpenTelemetry tracing |
| **Infra** | Docker Compose, Kubernetes-ready, HPA, health checks |

---

## 🚀 Quick Start

### Prerequisites
- Docker & Docker Compose
- Python 3.12+
- An OpenAI API key (optional for AI features)

### 1. Clone & Configure
```bash
cd "SearchEngine"
cp .env.example .env
# Edit .env: set SECRET_KEY and OPENAI_API_KEY
```

### 2. Start Services
```bash
docker compose up -d
```

### 3. Run Migrations
```bash
cd backend
pip install -e ".[dev]"
alembic upgrade head
```

### 4. Start the API
```bash
uvicorn main:app --reload --port 8000
```

### 5. Start Celery Workers
```bash
celery -A app.workers.worker worker --loglevel=info -Q crawl,index,embedding,analytics,cleanup,default
```

---

## 📡 API Reference

### Search
```
GET /api/search?q=python+async&type=web&ai=true
GET /api/search/autocomplete?q=pyt
GET /api/search/trending?period=daily
GET /api/search/suggest?q=machine+learning
```

### Authentication
```
POST /api/auth/register
POST /api/auth/login
POST /api/auth/refresh
POST /api/auth/api-keys
```

### Crawler
```
POST /api/crawl              — Submit URL
POST /api/crawl/domain       — Full domain crawl
GET  /api/crawl/status/{id}  — Job status
GET  /api/crawl/jobs         — List jobs
```

### Admin
```
GET /api/admin/health
GET /api/admin/stats
GET /api/admin/metrics       (Prometheus text)
```

**Interactive docs**: http://localhost:8000/docs

---

## 🐳 Services (Docker Compose)

| Service | Port | Description |
|---|---|---|
| FastAPI API | 8000 | Main application |
| PostgreSQL | 5432 | Primary database |
| Redis | 6379 | Cache + rate limiting |
| RabbitMQ | 5672 / 15672 | Message broker / Management UI |
| OpenSearch | 9200 | Search index |
| OpenSearch Dashboards | 5601 | Index exploration |
| Celery Flower | 5555 | Task monitoring |
| Prometheus | 9090 | Metrics collection |
| Grafana | 3000 | Dashboards (admin/admin) |

---

## 🏗️ Project Structure

```
SearchEngine/
├── backend/
│   ├── app/
│   │   ├── api/           # FastAPI routers
│   │   ├── core/          # Config, DB, Redis, OpenSearch, Security
│   │   ├── middleware/    # Rate limiting, logging, security headers
│   │   ├── models/        # SQLAlchemy ORM models
│   │   ├── repositories/  # Data access layer
│   │   ├── schemas/       # Pydantic v2 schemas
│   │   ├── services/
│   │   │   ├── ai/        # OpenAI provider, RAG, summarisation
│   │   │   ├── search/    # Search, ranking, autocomplete
│   │   │   ├── crawler/   # AsyncCrawler, extractor, robots
│   │   │   └── indexing/  # IndexService, EmbeddingService
│   │   ├── tasks/         # Celery tasks
│   │   └── workers/       # Worker & Beat entry points
│   ├── alembic/           # Database migrations
│   ├── tests/             # Pytest test suite
│   └── main.py            # FastAPI application
├── k8s/                   # Kubernetes manifests
├── monitoring/            # Prometheus + Grafana configs
├── scripts/               # Init scripts
└── docker-compose.yml     # Full local stack
```

---

## 🧪 Testing

```bash
cd backend
pytest                          # All tests
pytest tests/test_auth.py       # Auth tests only
pytest -m unit                  # Unit tests only
pytest --cov=app --cov-report=html  # Coverage report
```

---

## ⚙️ Configuration

All configuration is via environment variables or `.env`. Key variables:

| Variable | Required | Default | Description |
|---|---|---|---|
| `SECRET_KEY` | ✅ | — | JWT signing key (≥32 chars) |
| `DATABASE_URL` | ✅ | — | PostgreSQL asyncpg URL |
| `REDIS_URL` | ✅ | — | Redis URL |
| `OPENSEARCH_URL` | ✅ | — | OpenSearch URL |
| `OPENAI_API_KEY` | For AI | — | OpenAI API key |
| `APP_ENV` | — | `development` | Environment |
| `RATE_LIMIT_REQUESTS` | — | `100` | Requests per window |

---

## 🤝 Tech Stack

Python 3.12 · FastAPI · SQLAlchemy 2.0 · PostgreSQL · OpenSearch · Redis · Celery · RabbitMQ · HTTPX · Playwright · BeautifulSoup4 · OpenAI · Pydantic v2 · Prometheus · Grafana · OpenTelemetry · Alembic · Docker · Kubernetes# search-engine
