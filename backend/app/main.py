import pathlib

from fastapi import FastAPI
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from starlette.staticfiles import StaticFiles
from pathlib import Path
from backend.app.router.user import router as user_router
app = FastAPI()

#将来加上对应的路由分支
app.include_router(user_router)

#加载环境变量

load_dotenv()


# 集成限流中间件
# RateLimitMiddleware 基于令牌桶实现，每 60 秒允许 100 个请求
# 正式部署时可根据接口负载调整限流策略
# 所有限流（包括路由上的 Depends(rate_limit(...))）通过 RATE_LIMIT_ENABLED=false 一键关闭
# app.add_middleware(RateLimitMiddleware, limit=100, window=60)

#添加跨域中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

media_dir = Path.cwd().parent.parent / "media"
Path(media_dir).mkdir(parents=True, exist_ok=True)
app.mount("/media",StaticFiles(directory=media_dir),name="media")

@app.get("/health")
async def health_check():
    return {"message":"The service is healthy"}





