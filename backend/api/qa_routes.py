from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from backend.services.qa_service import QAService
from backend.models.video import get_db, Video
from sqlalchemy.orm import Session
from fastapi import Depends

router = APIRouter(tags=["问答功能"])
qa_service = QAService() 
# 请求模型
class QARequest(BaseModel):
    question: str
    context: list[dict] =[]
# 提问接口
@router.post("/qa/ask")
async def ask_question(request: QARequest):
    try:
        # 调用回答生成服务，传入上下文
        result = qa_service.answer_question(
            question=request.question,
            context=request.context
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
# 获取问答统计
@router.get("/qa/stats")
def get_qa_stats(db: Session = Depends(get_db)):
    # 实际项目中应该有专门的问答记录表，这里简化为固定值
    return {"total_questions": 0}