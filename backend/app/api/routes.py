from fastapi import APIRouter

router = APIRouter()


@router.get("/")
def home():
    return {
        "message": "Welcome to Search Engine API"
    }


@router.get("/health")
def health():
    return {
        "status": "healthy"
    }


@router.get("/search")
def search(q: str):
    return {
        "query": q,
        "results": []
    }