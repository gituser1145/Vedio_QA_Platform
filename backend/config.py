import os
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# 基础配置
PROJECT_NAME = "Video_QA_Platform"
API_V1_STR = "/api/v1"

# 数据存储路径
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "../data")
os.makedirs(DATA_DIR, exist_ok=True)

# 数据库配置
SQLITE_DB_PATH = os.path.join(DATA_DIR, "video_metadata.db")
VECTOR_DB_PATH = os.path.join(DATA_DIR, "vector_db")

# YouTube配置
YOUTUBE_TRANSCRIPT_LANGUAGES = ["en", "zh-Hans", "zh-Hant", "ja", "en-GB", "es","en-US"]  # 优先获取的字幕语言

# LLM配置（默认使用开源模型，可替换为OpenAI API）
USE_OPENAI = False
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"  # 轻量级嵌入模型

USE_DEEPSEEK = True  # 启用用DeepSeek API
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_API_BASE = "https://api.deepseek.com/v1"
YOUTUBE_API_KEY = "AIzaSyAlARTFG4AVUCQo2oQItDb7fhj7C186RC8"