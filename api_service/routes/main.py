from fastapi import APIRouter, HTTPException, Header, BackgroundTasks
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from typing import Dict, Any
import logging

from ..transform_recipe import main
from ..utils.usage_tracker import UsageTracker
from ..sources.factory import ContentSourceFactory

LOGGER = logging.getLogger(__name__)
router = APIRouter()
usage_tracker = UsageTracker()


class RecipeRequest(BaseModel):
    pasted_text: str
    notion_api_key: str
    database_id: str


class TokenResponse(BaseModel):
    token: str
    max_usage: int


class UserRegistrationRequest(BaseModel):
    name: str
    wechat_id: str  # 微信号
    secret: str  # 开门咒语


def get_recipe_info(pasted_text: str) -> Dict[str, Any]:
    """获取食谱基本信息（标题等），用于立即返回"""
    try:
        # 获取对应的内容处理器
        source = ContentSourceFactory.create_source(pasted_text)
        if not source:
            return {"error": "Unsupported content source"}

        # 提取URL
        url = source.extract_url(pasted_text)
        if not url and not getattr(source, "allows_empty_url", False):
            return {"error": "Failed to extract URL"}

        # 提取内容（包含标题）
        content = source.extract_content(url or pasted_text)
        if not content:
            return {"error": "Failed to extract content"}

        return {
            "title": content.get("title"),
            "source": source.get_source_name(),
            "content_type": content.get("type")
        }
    except Exception as e:
        LOGGER.warning(f"Failed to get recipe info: {str(e)}")
        return {"error": str(e)}


# 创建一个后台任务函数
async def process_recipe_task(pasted_text: str, notion_api_key: str, database_id: str, token: str):
    """在后台处理食谱"""
    try:
        LOGGER.info(f"Background processing recipe for database: {database_id}")

        result = main(pasted_text=pasted_text, notion_api_key=notion_api_key, database_id=database_id)

        LOGGER.info(f"Background processing completed: {result.get('title', 'No title')}")
    except Exception as e:
        LOGGER.error(f"Background processing failed: {str(e)}")


@router.post("/recipe")
async def process_recipe(
    request: RecipeRequest, background_tasks: BackgroundTasks, token: str = Header(...)
) -> Dict[str, Any]:
    """处理食谱内容并保存到 Notion 数据库"""
    try:
        # 检查 token 使用限制
        if not usage_tracker.check_token_usage(token):
            raise HTTPException(status_code=403, detail="Token invalid or usage limit exceeded")

        if not request.pasted_text:
            raise HTTPException(status_code=400, detail="Empty content")
        if not request.notion_api_key:
            raise HTTPException(status_code=400, detail="Notion API key is required")
        if not request.database_id:
            raise HTTPException(status_code=400, detail="Database ID is required")

        LOGGER.info(f"Received recipe request for database: {request.database_id}")

        # 快速获取食谱基本信息
        recipe_info = get_recipe_info(request.pasted_text)
        LOGGER.info(f"Extracted recipe info: {recipe_info}")

        # 添加后台任务
        background_tasks.add_task(
            process_recipe_task, request.pasted_text, request.notion_api_key, request.database_id, token
        )

        # 立即返回响应，包含标题信息
        response = {"status": "success", "message": "Recipe processing started in background"}
        
        # 如果成功提取到信息，添加到响应中
        if "error" not in recipe_info:
            if recipe_info.get("title"):
                response["title"] = recipe_info["title"]
            if recipe_info.get("source"):
                response["source"] = recipe_info["source"]
        
        LOGGER.info(f"Response: {response}")
        return response

    except Exception as e:
        LOGGER.error(f"Request handling failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# 管理员接口：创建新的 token
@router.post("/admin/create_token")
async def create_token(max_usage: int = 100) -> TokenResponse:
    """创建新的访问 token"""
    token = usage_tracker.create_token(max_usage)
    return TokenResponse(token=token, max_usage=max_usage)


# 查询 token 使用情况
@router.get("/token/usage/{token}")
async def get_token_usage(token: str):
    """查看 token 使用情况"""
    usage = usage_tracker.get_token_usage(token)
    if not usage:
        raise HTTPException(status_code=404, detail="Token not found")
    return usage


@router.post("/register")
async def register_user(request: UserRegistrationRequest) -> Dict[str, Any]:
    """用户注册并获取 token"""
    try:
        # 检查必填字段
        if not request.name.strip():
            raise HTTPException(status_code=400, detail="请输入你的名字")
        if not request.wechat_id.strip():
            raise HTTPException(status_code=400, detail="请输入你的微信号")
        if not request.secret.strip():
            raise HTTPException(status_code=400, detail="请输入通行口令")
        
        # 验证咒语（这里需要导入验证函数，暂时使用简单验证）
        if request.secret not in ["我有好东西", "不是办法"]:
            raise HTTPException(status_code=400, detail="叮！这个开门咒语似乎不对～再施法一次吧 🪄")
        
        max_usage = 88 if request.secret == "我有好东西" else 30
        
        # 为用户创建 token
        token = usage_tracker.create_token_for_user(
            user_name=request.name,
            wechat_id=request.wechat_id,
            secret_code=request.secret,
            max_usage=max_usage
        )
        
        LOGGER.info(f"User registered successfully: {request.name}, secret_code: {request.secret}, max_usage: {max_usage}")
        
        return {
            "status": "success",
            "message": f"门已开启，欢迎入场 🎉",
            "token": token,
            "max_usage": max_usage
        }
    except Exception as e:
        LOGGER.error(f"User registration failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e)) 
