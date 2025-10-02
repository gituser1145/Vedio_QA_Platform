from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html
from starlette.staticfiles import StaticFiles
import sys
import os

# 解决模块导入问题（添加项目路径）
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.append(project_root)

# 静态文件目录绝对路径（关键修复）
static_dir = os.path.join(project_root, "statics")

from backend.config import PROJECT_NAME, API_V1_STR
from backend.api import video_routes, qa_routes

# 创建FastAPI应用
app = FastAPI(
    title=PROJECT_NAME,
    description="视频问答平台后端API",
    version="1.0.0",
    # 禁用默认的docs资源，使用自定义静态文件
    docs_url=None,
    redoc_url=None
)

# 挂载静态文件（带路径检查）
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")
    print(f"静态文件目录已挂载: {static_dir}")
else:
    print(f"警告: 静态文件目录不存在 - {static_dir}")
    print("请确认statics文件夹与main.py在同一目录下")

# 自定义Swagger UI（使用本地静态文件）
@app.get("/docs", include_in_schema=False)
async def custom_swagger_ui_html():
    return get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title="Custom Swagger UI",
        swagger_js_url="/static/swagger-ui-bundle.js",
        swagger_css_url="/static/swagger-ui.css"
    )

# 配置跨域（开发环境）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:3000", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(video_routes.router, prefix=API_V1_STR)
app.include_router(qa_routes.router, prefix=API_V1_STR)

# 根路径测试
@app.get("/")
async def root():
    return {"message": "VideoQA Platform API is running"}
# 添加服务启动代码
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True
    )
