from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.models.entities import AnalyticsSnapshot

router = APIRouter(prefix="/api", tags=["analytics"])


@router.get("/analytics")
def get_analytics(db: Session = Depends(get_db)):
    count = db.query(AnalyticsSnapshot).count()
    return {
        "youtube_connected": False,
        "snapshots_count": count,
        "message": "YouTube Data API is not connected. Videos are exported locally for manual upload.",
        "snapshots": [],
    }
