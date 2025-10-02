from sqlalchemy import Column, String, DateTime, Boolean, Text, Integer
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine
from datetime import datetime
from backend.config import SQLITE_DB_PATH

# 初始化数据库
Base = declarative_base()
engine = create_engine(f"sqlite:///{SQLITE_DB_PATH}")
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 视频元数据模型
class Video(Base):
    __tablename__ = "videos"
    
    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(String(50), unique=True, index=True, comment="平台视频ID（如YouTube的video_id）")
    platform = Column(String(20), default="youtube", comment="视频平台")
    url = Column(String(255), comment="视频URL")
    title = Column(String(255), comment="视频标题")
    category = Column(String(50), comment="分类")
    notes = Column(Text, nullable=True, comment="备注")
    duration = Column(String(20), nullable=True, comment="时长")
    thumbnail = Column(String(255), nullable=True, comment="缩略图URL")
    added_at = Column(DateTime, default=datetime.utcnow, comment="添加时间")
    analyzed = Column(Boolean, default=False, comment="是否已分析")
    transcript = Column(Text, nullable=True, comment="字幕文本")

# 创建数据表
Base.metadata.create_all(bind=engine)

# 获取数据库会话
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()