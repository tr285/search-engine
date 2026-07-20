"""
Search and analytics repositories.
"""
from __future__ import annotations

from app.models.search import (
    SearchHistory,
    SearchAnalytics,
    TrendingQuery,
    SearchSuggestion,
    ClickHistory,
)
from google.cloud import firestore
import hashlib
import uuid
from datetime import date, datetime, timezone

from app.repositories.base import BaseRepository


def query_hash(query: str) -> str:
    return hashlib.md5(query.lower().strip().encode()).hexdigest()


class SearchHistoryRepository(BaseRepository[SearchHistory]):
    model = SearchHistory
    collection_name = "search_history"

    async def add_search(
        self,
        query: str,
        search_type: str = "web",
        results_count: int = 0,
        response_time_ms: int | None = None,
        user_id: uuid.UUID | None = None,
        session_id: str | None = None,
        language: str | None = None,
        safe_search: bool = True,
        filters: dict | None = None,
    ) -> SearchHistory:
        return await self.create(
            id=uuid.uuid4(),
            query=query,
            search_type=search_type,
            results_count=results_count,
            response_time_ms=response_time_ms,
            user_id=str(user_id) if user_id else None,
            session_id=session_id,
            language=language,
            safe_search=safe_search,
            filters=filters or {},
            created_at=datetime.now(tz=timezone.utc).isoformat(),
        )

    async def get_user_history(
        self, user_id: uuid.UUID | str, *, limit: int = 50
    ) -> list[SearchHistory]:
        query = self.collection.where(filter="user_id", op_string="==", value=str(user_id))
        query = query.order_by("created_at", direction=firestore.Query.DESCENDING).limit(limit)
        results = []
        async for doc in query.stream():
            data = doc.to_dict()
            if data:
                results.append(self.model(**data))
        return results

    async def delete_user_history(self, user_id: uuid.UUID | str) -> int:
        query = self.collection.where(filter="user_id", op_string="==", value=str(user_id))
        deleted_count = 0
        batch = self.db.batch()
        
        async for doc in query.stream():
            batch.delete(doc.reference)
            deleted_count += 1
            if deleted_count % 500 == 0:
                await batch.commit()
                batch = self.db.batch()
                
        if deleted_count % 500 != 0:
            await batch.commit()
            
        return deleted_count


class ClickHistoryRepository(BaseRepository[ClickHistory]):
    model = ClickHistory
    collection_name = "click_history"

    async def add_click(
        self,
        search_query: str,
        clicked_url: str,
        user_id: uuid.UUID | None = None,
        session_id: str | None = None,
        position: int | None = None,
    ) -> ClickHistory:
        return await self.create(
            id=uuid.uuid4(),
            search_query=search_query,
            clicked_url=clicked_url,
            user_id=str(user_id) if user_id else None,
            session_id=session_id,
            clicked_position=position,
            created_at=datetime.now(tz=timezone.utc).isoformat(),
        )


class SearchAnalyticsRepository(BaseRepository[SearchAnalytics]):
    model = SearchAnalytics
    collection_name = "search_analytics"

    async def increment_search_count(
        self,
        query: str,
        search_type: str = "web",
        response_time_ms: float = 0,
        had_results: bool = True,
    ) -> None:
        q_hash = query_hash(query)
        today = date.today().isoformat()
        
        fs_query = self.collection.where(filter="query_hash", op_string="==", value=q_hash).where(filter="date_bucket", op_string="==", value=today).limit(1)
        
        existing_doc = None
        async for doc in fs_query.stream():
            existing_doc = doc
            break
            
        if existing_doc:
            update_data = {"search_count": firestore.Increment(1)}
            if not had_results:
                update_data["zero_results_count"] = firestore.Increment(1)
            await existing_doc.reference.update(update_data)
        else:
            await self.create(
                id=uuid.uuid4(),
                query=query,
                query_hash=q_hash,
                date_bucket=today,
                search_type=search_type,
                search_count=1,
                zero_results_count=0 if had_results else 1,
            )

    async def get_top_queries(self, limit: int = 20, days: int = 7) -> list[dict]:
        from datetime import timedelta
        cutoff = (datetime.now(tz=timezone.utc).date() - timedelta(days=days)).isoformat()
        
        query = self.collection.where(filter="date_bucket", op_string=">=", value=cutoff)
        
        query_counts = {}
        async for doc in query.stream():
            data = doc.to_dict()
            if data:
                q = data.get("query")
                count = data.get("search_count", 0)
                if q:
                    query_counts[q] = query_counts.get(q, 0) + count
                    
        sorted_queries = sorted(query_counts.items(), key=lambda x: x[1], reverse=True)[:limit]
        return [{"query": q, "count": c} for q, c in sorted_queries]

    async def get_total_searches_today(self) -> int:
        today = date.today().isoformat()
        query = self.collection.where(filter="date_bucket", op_string="==", value=today)
        
        total = 0
        async for doc in query.stream():
            data = doc.to_dict()
            if data:
                total += data.get("search_count", 0)
        return total


class TrendingQueryRepository(BaseRepository[TrendingQuery]):
    model = TrendingQuery
    collection_name = "trending_queries"

    async def get_trending(self, period: str = "daily", limit: int = 10) -> list[TrendingQuery]:
        query = self.collection.where(filter="period", op_string="==", value=period)
        query = query.order_by("rank", direction=firestore.Query.ASCENDING).limit(limit)
        
        results = []
        async for doc in query.stream():
            data = doc.to_dict()
            if data:
                results.append(self.model(**data))
        return results


class SearchSuggestionRepository(BaseRepository[SearchSuggestion]):
    model = SearchSuggestion
    collection_name = "search_suggestions"

    async def get_suggestions(self, prefix: str, limit: int = 10) -> list[SearchSuggestion]:
        # Prefix matching trick in Firestore
        end_prefix = prefix[:-1] + chr(ord(prefix[-1]) + 1)
        query = self.collection.where(filter="query", op_string=">=", value=prefix).where(filter="query", op_string="<", value=end_prefix)
        query = query.where(filter="is_active", op_string="==", value=True)
        query = query.order_by("query").limit(limit * 2) # We fetch more and sort manually since Firestore needs to order by inequality first
        
        results = []
        async for doc in query.stream():
            data = doc.to_dict()
            if data:
                results.append(self.model(**data))
                
        # Sort by weight locally
        results.sort(key=lambda x: x.weight, reverse=True)
        return results[:limit]

    async def upsert_suggestion(self, query: str, weight: int = 100) -> SearchSuggestion:
        q_hash = query_hash(query)
        existing = await self.get_by_field("query_hash", q_hash)
        if existing:
            await self.update_by_id(existing.id, weight=weight)
            existing.weight = weight
            return existing
        return await self.create(
            id=uuid.uuid4(),
            query=query,
            query_hash=q_hash,
            weight=weight,
            suggestion_type="organic",
            is_active=True,
        )
