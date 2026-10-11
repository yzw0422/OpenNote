from backend.app.db.db_config import get_db, AsyncSessionLocal
from backend.app.db.redis_config import connect_redis
from backend.app.utils.auth_utils import get_current_user_id
from fastapi import APIRouter, Depends, UploadFile, HTTPException
from backend.app.services.user import register_user,login_user,reset_user_password,refresh_token_,update_user as update_user_service
from backend.app.schema.user_schemas import RegisterRequest, LoginRequest, ResetPasswordRequest,TokenRefreshRequest,UserUpdateRequest
from backend.app.utils.auth_utils import get_user_info_from_redis,blacklist_token
from fastapi.security import HTTPAuthorizationCredentials,HTTPBearer
from app.models.user_model import User
from pathlib import Path
from fastapi.responses import FileResponse
from shortuuid import uuid as short_uuid
import os
security = HTTPBearer()
router = APIRouter(
    prefix="/user",
    tags=["user"],
)
file_router = APIRouter(
    prefix="/file",
    tags=["file"],
)
@router.post("/register")
async def register(register_request: RegisterRequest,db=Depends(get_db)):
    user,token = await register_user(db,register_request)
    return {
        "status":200,
        "message": "注册成功",
        "user":user.model_dump(),
        "token":token
    }

@router.post("/login")
async def login(login_request: LoginRequest,db=Depends(get_db)):
    user,token = await login_user(db,login_request)
    return {
        "message": "登录成功",
        "user":user.model_dump(),
        "token":token
    }

@router.get("/detail")
async def detail(user_id:str = Depends(get_current_user_id)):
    user_info = await get_user_info_from_redis(user_id)
    return user_info

@router.post("/reset_password")
async def reset_password(reset_password_request: ResetPasswordRequest,user_id:str = Depends(get_current_user_id),db=Depends(get_db),credentials:HTTPAuthorizationCredentials = Depends(security)):
    token=credentials.credentials
    await reset_user_password(db,user_id,token,reset_password_request)
    return {
    "message": "密码重置成功",
    "token":token
    }
@router.post("/refresh_token")
async def refresh_token(refresh_token_request: TokenRefreshRequest,db=Depends(get_db),user_id:str = Depends(get_current_user_id)):
    token,exp=await refresh_token_(db,refresh_token_request.token,user_id)
    return {
        "message": "刷新token成功",
        "token":token,
        "expire_time":exp
    }

@router.post("/update")
async def update_user(update_request: UserUpdateRequest,user_id:str = Depends(get_current_user_id),db=Depends(get_db),credentials:HTTPAuthorizationCredentials = Depends(security)):
    token=credentials.credentials
    user_info,token = await update_user_service(db,user_id,token,update_request)
    return {
        "message":"更新成功",
        "user": user_info.model_dump(),
        "token":token
    }

@router.post("/logout")
async def logout(credentials:HTTPAuthorizationCredentials = Depends(security)):
    token=credentials.credentials
    await blacklist_token(token)
    return {
        "message":"退出成功"
    }
def _get_media_dir():
    media_dir = Path(__file__).parent.parent / f"media"
    if not media_dir.exists():
        media_dir.mkdir(parents=True, exist_ok=True)
    img_dir = Path(__file__).parent.parent / f"media"/"images"
    if not img_dir.exists():
        img_dir.mkdir(parents=True, exist_ok=True)
    return media_dir

@file_router.post("/upload")
async def upload_file(
        file: UploadFile,
        user_id:str = Depends(get_current_user_id)
):
    media_dir = _get_media_dir()
    filename = short_uuid() + os.path.splitext(file.filename or ".bin")[1]
    filepath = os.path.join(media_dir, "images", filename)
    try:
        content = await file.read()
        with open(filepath, "wb") as f:
            f.write(content)
    except Exception as e:
        raise HTTPException(status_code=500, detail="文件上传失败")

    file_url = "media/images/" + filename

    async with AsyncSessionLocal() as db_session:
        user = await db_session.get(User, user_id)
        if not user:
            raise HTTPException(
                status_code=404,
                detail="用户不存在"
            )
        user.avatar = file_url
        await db_session.commit()
        redis_client = await connect_redis()
        await redis_client.delete(f"user:{user_id}")

    return {
        "success": True,
        "data": {
            "url": file_url,
            "alt": "当前加载较为缓慢，请稍后重试",
            "href": file_url,
        },
    }

@file_router.post("/image")
async def get_image(url:str):
    #返回图片
    if not os.path.isfile(url):
        raise HTTPException(status_code=404, detail="图片不存在")
    return FileResponse(url)