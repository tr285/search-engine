"""
Generic async repository providing CRUD operations for Firestore.
All concrete repositories extend BaseRepository[T].
"""
from __future__ import annotations

import uuid
from typing import Any, Generic, TypeVar

from google.cloud.firestore import AsyncClient, AsyncDocumentReference
from pydantic import BaseModel

ModelT = TypeVar("ModelT", bound=BaseModel)


class BaseRepository(Generic[ModelT]):
    """
    Generic async CRUD repository for Firestore.

    Usage:
        class UserRepository(BaseRepository[User]):
            model = User
            collection_name = "users"
    """

    model: type[ModelT]
    collection_name: str

    def __init__(self, db: AsyncClient) -> None:
        self.db = db
        if not hasattr(self, "collection_name"):
            self.collection_name = self.model.__name__.lower() + "s"
        self.collection = self.db.collection(self.collection_name)

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------
    async def get_by_id(self, record_id: uuid.UUID | str) -> ModelT | None:
        doc_ref = self.collection.document(str(record_id))
        doc = await doc_ref.get()
        if doc.exists:
            data = doc.to_dict()
            if data:
                return self.model(**data)
        return None

    async def get_all(
        self,
        *,
        offset: int = 0,
        limit: int = 100,
        order_by: str | None = None,
    ) -> list[ModelT]:
        query = self.collection
        if order_by:
            query = query.order_by(order_by)
        if limit:
            query = query.limit(limit)
            
        # Note: Proper offset in Firestore requires cursors, this is simplified
        if offset > 0:
            query = query.offset(offset)

        docs = query.stream()
        results = []
        async for doc in docs:
            data = doc.to_dict()
            if data:
                results.append(self.model(**data))
        return results

    async def get_by_field(self, field_name: str, value: Any) -> ModelT | None:
        query = self.collection.where(filter=field_name, op_string="==", value=value).limit(1)
        async for doc in query.stream():
            data = doc.to_dict()
            if data:
                return self.model(**data)
        return None

    async def get_many_by_field(
        self, field_name: str, value: Any, *, limit: int = 100
    ) -> list[ModelT]:
        query = self.collection.where(filter=field_name, op_string="==", value=value).limit(limit)
        results = []
        async for doc in query.stream():
            data = doc.to_dict()
            if data:
                results.append(self.model(**data))
        return results

    async def count(self, *filters: Any) -> int:
        # Simplified count for Firestore, filters are ignored for now
        agg_query = self.collection.count()
        results = await agg_query.get()
        return results[0][0].value if results else 0

    async def exists(self, field_name: str, value: Any) -> bool:
        doc = await self.get_by_field(field_name, value)
        return doc is not None

    # ------------------------------------------------------------------
    # Write
    # ------------------------------------------------------------------
    async def create(self, **kwargs: Any) -> ModelT:
        if "id" not in kwargs or not kwargs["id"]:
            kwargs["id"] = uuid.uuid4()
            
        record_id = str(kwargs["id"])
        instance = self.model(**kwargs)
        doc_ref = self.collection.document(record_id)
        await doc_ref.set(instance.model_dump(mode="json"))
        return instance

    async def create_many(self, items: list[dict[str, Any]]) -> list[ModelT]:
        batch = self.db.batch()
        instances = []
        for item in items:
            if "id" not in item or not item["id"]:
                item["id"] = uuid.uuid4()
            record_id = str(item["id"])
            instance = self.model(**item)
            doc_ref = self.collection.document(record_id)
            batch.set(doc_ref, instance.model_dump(mode="json"))
            instances.append(instance)
            
        await batch.commit()
        return instances

    async def update_by_id(self, record_id: uuid.UUID | str, **kwargs: Any) -> ModelT | None:
        doc_ref = self.collection.document(str(record_id))
        doc = await doc_ref.get()
        if not doc.exists:
            return None
            
        await doc_ref.update(kwargs) # type: ignore
        
        updated_doc = await doc_ref.get()
        data = updated_doc.to_dict()
        if data:
            return self.model(**data)
        return None

    async def delete_by_id(self, record_id: uuid.UUID | str) -> bool:
        doc_ref = self.collection.document(str(record_id))
        await doc_ref.delete()
        return True

    async def save(self, instance: ModelT) -> ModelT:
        record_id = str(getattr(instance, "id", uuid.uuid4()))
        doc_ref = self.collection.document(record_id)
        await doc_ref.set(instance.model_dump(mode="json"))
        return instance

    # ------------------------------------------------------------------
    # Pagination helper
    # ------------------------------------------------------------------
    async def paginate(
        self,
        *filters: Any,
        page: int = 1,
        per_page: int = 20,
        order_by: str | None = None,
    ) -> tuple[list[ModelT], int]:
        offset = (page - 1) * per_page
        total = await self.count()
        results = await self.get_all(offset=offset, limit=per_page, order_by=order_by)
        return results, total
