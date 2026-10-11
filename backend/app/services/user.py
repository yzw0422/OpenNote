from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.schema.user_schemas import RegisterRequest,UserResponse,LoginRequest,UserUpdateRequest,ResetPasswordRequest,TokenRefreshRequest
from backend.app.models.user_model import User
from sqlalchemy import select
from backend.app.utils.auth_utils import verify_password, hash_password, generate_token, blacklist_token, \
   get_user_info_from_redis, decode_django_jwt
import time


def _user_to_response(user: User) -> UserResponse:
   return UserResponse(
      uuid=user.uuid,
      user_id=user.uuid,
      id=user.uuid,
      username=user.username,
      email=user.email,
      telephone=user.telephone,
      gender=user.gender,
      bio=user.bio,
      avatar=user.avatar,
      status=user.status,
      date_joined=user.data_joined,
      last_login=user.last_login,
      is_active=user.is_active,
   )


async def register_user(db: AsyncSession, request: RegisterRequest):
   stmt = select(User).where((User.username == request.username) or (User.email == request.email) or (User.telephone == request.telephone))
   result = await db.execute(stmt)
   user = result.scalar_one_or_none()
   if not user:
      raise HTTPException(status_code=400, detail="用户名或者邮箱或者手机号已存在")
   add_user = User(username=request.username, email=request.email,telephone= request.telephone,password= hash_password(request.password))
   db.add(add_user)
   await db.commit()
   await db.refresh(add_user)
   token,_ = generate_token(add_user.uuid,add_user.username,add_user.email)
   return _user_to_response(add_user), token

async def login_user(db: AsyncSession, request: LoginRequest):
   stmt = select(User).where((User.username == request.username) and (User.password == request.password))
   result = await db.execute(stmt)
   user = result.scalar_one_or_none()
   if not user:
      raise HTTPException(status_code=400, detail="用户名或者密码错误")
   if not verify_password(request.password, user.password):
      raise HTTPException(status_code=400, detail="密码错误")
   token,_ = generate_token(user.uuid,user.username,user.password)
   return _user_to_response(user), token


async def update_user(db: AsyncSession, user_id:str,token:str, request: UserUpdateRequest):
   stmt = select(User).where(User.uuid == user_id)
   result = await db.execute(stmt)
   user = result.scalar_one_or_none()
   if not user:
      raise HTTPException(status_code=400, detail="用户不存在")
   if request.username:
      user.username = request.username
   if request.telephone:
      user.telephone = request.telephone
   if request.gender:
      user.gender = request.gender
   if request.bio:
      user.bio = request.bio
   if request.avatar:
      user.avatar = request.avatar
   await db.commit()
   await db.refresh(user)
   await blacklist_token(token)
   token,exp = generate_token(user.uuid,user.username,user.email)
   return _user_to_response(user), token

async def reset_user_password(db: AsyncSession, user_id:str,token:str, request: ResetPasswordRequest):
   stmt = select(User).where(User.uuid == user_id)
   result = await db.execute(stmt)
   user = result.scalar_one_or_none()
   if not user:
      raise HTTPException(status_code=400, detail="用户不存在")
   if not verify_password(request.old_password, user.password):
      raise HTTPException(status_code=400, detail="旧密码错误")
   if request.new_password != request.confirm_password:
      raise HTTPException(status_code=400, detail="新密码和确认密码不一致")
   user.password = hash_password(request.new_password)
   await db.commit()
   await db.refresh(user)
   await blacklist_token(token)
   return _user_to_response(user)

async def refresh_token_(db: AsyncSession, token:str,user_id:str):
   payload = await decode_django_jwt(token)
   if not payload:
      raise HTTPException(status_code=400, detail="token错误")
   if payload.get("user_id") != user_id:
      raise HTTPException(status_code=400, detail="token错误")
   if float(payload.get("exp")) < time.time():
      raise HTTPException(status_code=400, detail="token过期")
   result = await db.execute(select(User).where(User.uuid == user_id))
   user = await result.scalar_one_or_none()
   if not user:
      raise HTTPException(status_code=401, detail="用户不存在")
   if not user.is_active:
      raise HTTPException(status_code=401, detail="用户状态异常")
   await blacklist_token(token)
   token_and_exp = generate_token(user.uuid,user.username,user.email)
   return token_and_exp

