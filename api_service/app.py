from fastapi import FastAPI, HTTPException, Header, BackgroundTasks, Request
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Dict, Any, Optional
import logging
from fastapi.responses import HTMLResponse

# 导入 config 模块以确保环境变量被加载
from . import config
from .transform_recipe import main
from .utils.usage_tracker import UsageTracker
from .sources.factory import ContentSourceFactory

LOGGER = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

APP = FastAPI()
usage_tracker = UsageTracker()

# 配置模板和静态文件
templates = Jinja2Templates(directory="api_service/templates")
APP.mount("/static", StaticFiles(directory="api_service/static"), name="static")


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


class XhsRegistrationRequest(BaseModel):
    name: str
    order_id: str  # 小红书订单ID
    package_type: str  # 套餐类型: basic_30, premium_500


@APP.get("/", response_class=HTMLResponse)
async def root(request: Request):
    """欢迎页面"""
    return templates.TemplateResponse("home.html", {"request": request})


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
async def process_recipe_task(pasted_text: str, notion_api_key: str, database_id: str):
    """在后台处理食谱"""
    try:
        LOGGER.info(f"Background processing recipe for database: {database_id}")

        result = main(pasted_text=pasted_text, notion_api_key=notion_api_key, database_id=database_id)

        LOGGER.info(f"Background processing completed: {result.get('title', 'No title')}")
    except Exception as e:
        LOGGER.error(f"Background processing failed: {str(e)}")


@APP.post("/recipe")
async def process_recipe(
    request: RecipeRequest, background_tasks: BackgroundTasks
) -> Dict[str, Any]:
    """处理食谱内容并保存到 Notion 数据库

    Request Body:
    - pasted_text: 食谱内容文本
    - notion_api_key: Notion API 密钥
    - database_id: Notion 数据库 ID

    Returns:
    - status: 处理状态
    - message: 处理消息
    - title: 菜谱标题（如果能提取到）
    """
    try:
        # 检查必填字段
        if not request.pasted_text:
            raise HTTPException(status_code=400, detail="食谱内容不能为空")
        if not request.notion_api_key:
            raise HTTPException(status_code=400, detail="Notion API key 是必需的")
        if not request.database_id:
            raise HTTPException(status_code=400, detail="Database ID 是必需的")

        # 检查 database_id 使用限制（每个数据库 50 次）
        if not usage_tracker.check_database_usage(request.database_id, max_usage=50):
            raise HTTPException(status_code=403, detail="您已使用完 50 次额度")

        LOGGER.info(f"Received recipe request for database: {request.database_id}")

        # 快速获取食谱基本信息
        recipe_info = get_recipe_info(request.pasted_text)
        LOGGER.info(f"Extracted recipe info: {recipe_info}")

        # 添加后台任务
        background_tasks.add_task(
            process_recipe_task, request.pasted_text, request.notion_api_key, request.database_id
        )

        # 立即返回响应，包含标题信息
        response = {"status": "success", "message": "食谱正在后台处理中"}
        
        # 如果成功提取到信息，添加到响应中
        if "error" not in recipe_info:
            if recipe_info.get("title"):
                response["title"] = recipe_info["title"]
            if recipe_info.get("source"):
                response["source"] = recipe_info["source"]
        
        LOGGER.info(f"Response: {response}")
        return response

    except HTTPException:
        raise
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


@APP.get("/register", response_class=HTMLResponse)
async def registration_page(request: Request):
    """用户注册页面"""
    return templates.TemplateResponse("register.html", {"request": request})


def validate_secret_and_get_usage(secret: str) -> tuple[bool, int]:
    """验证咒语并返回对应的使用次数
    
    Returns:
        (is_valid, max_usage)
    """
    # 定义不同咒语及其对应的使用次数
    secrets_config = {
        "我有好东西": 88,
        "不是办法": 30,
    }
    
    max_usage = secrets_config.get(secret.strip())
    if max_usage:
        return (True, max_usage)
    else:
        return (False, 0)


@APP.post("/register")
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
        
        # 验证咒语
        is_valid, max_usage = validate_secret_and_get_usage(request.secret)
        if not is_valid:
            raise HTTPException(status_code=400, detail="叮！这个开门咒语似乎不对～再施法一次吧 🪄")
        
        # 为用户创建 token
        token = usage_tracker.create_token_for_user(
            user_name=request.name,
            wechat_id=request.wechat_id,
            secret_code=request.secret,
            max_usage=max_usage
        )
        
        LOGGER.info(f"User registered successfully: {request.name}, max_usage: {max_usage}")
        
        return {
            "status": "success",
            "message": f"门已开启，欢迎入场 🎉",
            "token": token,
            "max_usage": max_usage
        }
    except HTTPException:
        raise
    except Exception as e:
        LOGGER.error(f"User registration failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@APP.get("/register/xhs", response_class=HTMLResponse)
async def xhs_registration_page(request: Request):
    """小红书用户注册页面"""
    return templates.TemplateResponse("register_xhs.html", {"request": request})


@APP.get("/usage/xhs", response_class=HTMLResponse)
async def xhs_usage_check_page(request: Request):
    """XHS用户专用的Token使用情况查询页面"""
    return templates.TemplateResponse("usage_xhs.html", {"request": request})


@APP.get("/usage", response_class=HTMLResponse)
async def usage_check_page(request: Request):
    """Token使用情况查询页面"""
    return templates.TemplateResponse("usage.html", {"request": request})


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("api_service.app:APP", host="0.0.0.0", port=8000, reload=True) 
