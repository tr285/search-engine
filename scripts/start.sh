#!/usr/bin/env bash
# start.sh — Development quick-start script
set -e

BACKEND_DIR="$(cd "$(dirname "$0")/../backend" && pwd)"
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"

echo "🔍 AI Search Engine — Development Start"
echo "========================================"

# Check .env exists
if [ ! -f "$ROOT_DIR/.env" ]; then
    echo "📋 Copying .env.example → .env"
    cp "$ROOT_DIR/.env.example" "$ROOT_DIR/.env"
    echo "⚠️  Please edit .env and set required values (SECRET_KEY, OPENAI_API_KEY, etc.)"
fi

# Start infrastructure with Docker Compose
echo ""
echo "🐳 Starting Docker services..."
cd "$ROOT_DIR"
docker compose up -d postgres redis rabbitmq opensearch

echo ""
echo "⏳ Waiting for services to be healthy..."
sleep 10

# Run DB migrations
echo ""
echo "🗄️  Running Alembic migrations..."
cd "$BACKEND_DIR"
alembic upgrade head

echo ""
echo "🚀 Starting FastAPI server..."
uvicorn main:app --host 0.0.0.0 --port 8000 --reload --log-level info

echo ""
echo "✅ Search engine running at: http://localhost:8000"
echo "📚 API docs at: http://localhost:8000/docs"
