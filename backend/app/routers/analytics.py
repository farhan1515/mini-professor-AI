from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.auth import require_professor, get_course_for
from app.services.analytics import get_course_analytics

router = APIRouter(prefix="/analytics", tags=["analytics"])

@router.get("/{course_id}")
async def course_analytics(
    course_id: str,
    db: AsyncSession = Depends(get_db),
    user=Depends(require_professor)
):
    """Get full analytics for a course."""
    await get_course_for(course_id, user, db, owner=True)

    try:
        data = await get_course_analytics(course_id, db)
    except Exception as e:
        print(f"⚠️ Analytics error: {e}")
        # Return empty analytics instead of crashing
        data = {
            "stats": {
                "total_students": 0, "active_students": 0,
                "total_questions": 0, "total_answers": 0,
                "total_documents": 0, "engagement_rate": 0
            },
            "analysis": {
                "top_topics": [], "confusion_areas": [],
                "suggested_additions": [], "sentiment": "neutral"
            },
            "recent_questions": []
        }
    return {"success": True, "data": data}