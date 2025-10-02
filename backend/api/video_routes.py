from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from backend.models.video import get_db, Video
from backend.services.youtube_service import YouTubeService
from backend.services.knowledge_service import KnowledgeService

router = APIRouter(tags=["视频管理"])

# 请求模型
class VideoCreateRequest(BaseModel):
    url: str
    category: str
    notes: str = ""

# 添加视频
@router.post("/videos")
def create_video(video: VideoCreateRequest, db: Session = Depends(get_db)):
    try:
        # 处理视频（获取信息+字幕）
        processed_video = YouTubeService.process_video(
            video.url, 
            video.category, 
            video.notes, 
            db
        )
        
        # 如果视频已分析，添加到知识库
        if processed_video.analyzed:
            knowledge_service = KnowledgeService()
            knowledge_service.add_video_to_knowledge(processed_video)
        
        return processed_video
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

# 获取视频列表
@router.get("/videos")
def get_videos(
    category: str = "all",
    search: str = "",
    db: Session = Depends(get_db)
):
    query = db.query(Video)
    
    # 分类筛选
    if category != "all":
        query = query.filter(Video.category == category)
    
    # 搜索筛选
    if search:
        query = query.filter(
            (Video.title.contains(search)) | 
            (Video.notes.contains(search))
        )
    
    return query.order_by(Video.added_at.desc()).all()

# 获取视频统计
@router.get("/videos/stats")
def get_video_stats(db: Session = Depends(get_db)):
    total = db.query(Video).count()
    analyzed = db.query(Video).filter(Video.analyzed == True).count()
    return {"total": total, "analyzed": analyzed}