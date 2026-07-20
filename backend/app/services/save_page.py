from app.models.page import Page
from app.core.firebase import SessionLocal

db = SessionLocal()

def save_page(data):

    page = Page(
        url=data["url"],
        title=data["title"],
        description="",
        content=data["content"]
    )

    db.add(page)
    db.commit()