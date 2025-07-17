from fastapi import FastAPI, HTTPException, Header, BackgroundTasks
from pydantic import BaseModel
from typing import Dict, Any, Optional
import logging

# 导入 config 模块以确保环境变量被加载
from . import config
from .transform_recipe import main
from .utils.usage_tracker import UsageTracker

LOGGER = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

APP = FastAPI()
usage_tracker = UsageTracker()


class RecipeRequest(BaseModel):
    pasted_text: str
    notion_api_key: str
    database_id: str


class TokenResponse(BaseModel):
    token: str
    max_usage: int


@APP.get("/")
async def root():
    return {"message": "Welcome to Recipe Transformer API"}


# 创建一个后台任务函数
async def process_recipe_task(pasted_text: str, notion_api_key: str, database_id: str, token: str):
    """在后台处理食谱"""
    try:
        LOGGER.info(f"Background processing recipe for database: {database_id}")

        result = main(pasted_text=pasted_text, notion_api_key=notion_api_key, database_id=database_id)

        LOGGER.info(f"Background processing completed: {result.get('title', 'No title')}")
    except Exception as e:
        LOGGER.error(f"Background processing failed: {str(e)}")


@APP.post("/recipe")
async def process_recipe(
    request: RecipeRequest, background_tasks: BackgroundTasks, token: str = Header(...)
) -> Dict[str, Any]:
    """处理食谱内容并保存到 Notion 数据库

    Request Body:
    - pasted_text: 食谱内容文本
    - notion_api_key: Notion API 密钥
    - database_id: Notion 数据库 ID

    Returns:
    - status: 处理状态
    - message: 处理消息
    """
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

        # 添加后台任务
        background_tasks.add_task(
            process_recipe_task, request.pasted_text, request.notion_api_key, request.database_id, token
        )

        # 立即返回响应，不等待处理完成
        return {"status": "success", "message": "Recipe processing started in background"}

    except Exception as e:
        LOGGER.error(f"Request handling failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# 管理员接口：创建新的 token
@APP.post("/admin/create_token")
async def create_token(max_usage: int = 100) -> TokenResponse:
    """创建新的访问 token"""
    token = usage_tracker.create_token(max_usage)
    return TokenResponse(token=token, max_usage=max_usage)


# 查询 token 使用情况
@APP.get("/token/usage/{token}")
async def get_token_usage(token: str):
    """查看 token 使用情况"""
    usage = usage_tracker.get_token_usage(token)
    if not usage:
        raise HTTPException(status_code=404, detail="Token not found")
    return usage


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("api_service.app:APP", host="0.0.0.0", port=8000, reload=True)
