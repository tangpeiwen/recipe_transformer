from fastapi import FastAPI, HTTPException, Header, BackgroundTasks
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


class XhsRegistrationRequest(BaseModel):
    name: str
    order_id: str  # 小红书订单ID
    package_type: str  # 套餐类型: basic_30, premium_500


@APP.get("/", response_class=HTMLResponse)
async def root():
    """欢迎页面"""
    html_content = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>欢迎来到 Flavr</title>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600&display=swap');
            
            /* CSS重置 - 确保跨平台一致性 */
            * {
                box-sizing: border-box;
                margin: 0;
                padding: 0;
            }
            
            html {
                font-size: 16px !important;
                -webkit-text-size-adjust: 100% !important;
                -ms-text-size-adjust: 100% !important;
            }
            
            body { 
                font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important; 
                max-width: 600px !important; 
                margin: 40px auto !important; 
                padding: 24px !important; 
                background: linear-gradient(135deg, #e9edc9 0%, #e2e4d2 100%) !important;
                min-height: 100vh !important;
                display: flex !important;
                align-items: center !important;
                justify-content: center !important;
                font-size: 16px !important;
                line-height: 1.5 !important;
            }
            .container {
                background: rgba(255, 255, 255, 0.95);
                padding: 60px 48px;
                border-radius: 24px;
                box-shadow: 0 20px 40px rgba(169, 132, 103, 0.12);
                backdrop-filter: blur(10px);
                border: 1px solid rgba(226, 228, 210, 0.4);
                width: 100%;
                text-align: center;
            }
            h1 { 
                margin: 0 0 20px 0; 
                font-size: 42px; 
                font-weight: 600;
                color: #6a6554;
                letter-spacing: -0.8px;
                line-height: 1.2;
            }
            .subtitle {
                color: #6a6554;
                font-size: 18px;
                margin-bottom: 40px;
                font-weight: 400;
                line-height: 1.6;
                opacity: 0.8;
            }
                         .features {
                 display: grid;
                 grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
                 gap: 20px;
                 margin: 40px 0;
             }
            .feature {
                background: rgba(226, 228, 210, 0.15);
                padding: 24px 20px;
                border-radius: 16px;
                border: 1px solid rgba(226, 228, 210, 0.3);
            }
            .feature-icon {
                font-size: 32px;
                margin-bottom: 12px;
            }
            .feature h3 {
                color: #6a6554;
                font-size: 16px;
                font-weight: 600;
                margin-bottom: 8px;
            }
            .feature p {
                color: #6a6554;
                font-size: 14px;
                opacity: 0.7;
                line-height: 1.4;
            }
            .nav-links {
                display: flex;
                gap: 16px;
                justify-content: center;
                flex-wrap: wrap;
                margin-top: 40px;
            }
            .nav-link {
                background: #9a9174;
                color: white;
                text-decoration: none;
                padding: 14px 24px;
                border-radius: 12px;
                font-weight: 500;
                font-size: 15px;
                transition: all 0.2s ease;
                display: inline-block;
            }
            .nav-link:hover {
                background: #87825f;
                transform: translateY(-1px);
                box-shadow: 0 8px 20px rgba(154, 145, 116, 0.3);
            }
            .nav-link.secondary {
                background: transparent;
                color: #9a9174;
                border: 2px solid #9a9174;
            }
            .nav-link.secondary:hover {
                background: #9a9174;
                color: white;
            }
            .footer {
                margin-top: 40px;
                padding-top: 24px;
                border-top: 1px solid rgba(226, 228, 210, 0.3);
                color: #6a6554;
                font-size: 13px;
                opacity: 0.6;
            }
            
                         /* 移动端响应式 */
             @media (max-width: 768px) {
                 body {
                     margin: 20px auto;
                     padding: 16px;
                 }
                 .container {
                     padding: 40px 32px;
                 }
                 h1 {
                     font-size: 36px;
                 }
                 .subtitle {
                     font-size: 16px;
                     margin-bottom: 32px;
                 }
                 .features {
                     grid-template-columns: repeat(2, 1fr);
                     gap: 16px;
                     margin: 32px 0;
                 }
                 .nav-links {
                     flex-direction: column;
                     gap: 12px;
                 }
             }
            
                         @media (max-width: 480px) {
                 .container {
                     padding: 32px 24px;
                 }
                 h1 {
                     font-size: 32px;
                 }
                 .subtitle {
                     font-size: 15px;
                 }
                 .features {
                     grid-template-columns: 1fr;
                     gap: 14px;
                 }
                 .feature {
                     padding: 20px 16px;
                 }
                 .feature h3 {
                     font-size: 15px;
                 }
                 .feature p {
                     font-size: 13px;
                 }
             }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🥂 欢迎来到 Flavr </h1>
            <p class="subtitle">智能食谱收藏工具，让食物管理变得简单优雅</p>
            
                         <div class="features">
                 <div class="feature">
                     <div class="feature-icon">🔗</div>
                     <h3>多平台支持</h3>
                     <p>支持小红书、下厨房、微信等多平台的菜谱链接</p>
                 </div>
                 <div class="feature">
                     <div class="feature-icon">🔍</div>
                     <h3>智能解析</h3>
                     <p>自动提取菜谱信息，智能整理食材和步骤</p>
                 </div>
                 <div class="feature">
                     <div class="feature-icon">📝</div>
                     <h3>Notion 集成</h3>
                     <p>一键保存到 Notion 数据库，建立个人食谱库</p>
                 </div>
                 <div class="feature">
                     <div class="feature-icon">⚡</div>
                     <h3>快捷指令</h3>
                     <p>iOS 快捷指令一键调用，随时随地保存心仪菜谱</p>
                 </div>
             </div>
            
            <div class="nav-links">
                <a href="/register" class="nav-link">开始注册</a>
                <a href="/usage" class="nav-link secondary">查看使用情况</a>
            </div>
        </div>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content)


def get_recipe_info(pasted_text: str) -> Dict[str, Any]:
    """获取食谱基本信息（标题等），用于立即返回"""
    try:
        # 获取对应的内容处理器
        source = ContentSourceFactory.create_source(pasted_text)
        if not source:
            return {"error": "Unsupported content source"}

        # 提取URL
        url = source.extract_url(pasted_text)
        if not url:
            return {"error": "Failed to extract URL"}

        # 提取内容（包含标题）
        content = source.extract_content(url)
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
    - title: 菜谱标题（如果能提取到）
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
async def registration_page():
    """用户注册页面"""
    html_content = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Flavr - 注册</title>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600&display=swap');
            
            body { 
                font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; 
                max-width: 480px; 
                margin: 40px auto; 
                padding: 24px; 
                background: linear-gradient(135deg, #e9edc9 0%, #e2e4d2 100%);
                min-height: 100vh;
                display: flex;
                align-items: center;
                justify-content: center;
            }
            .container {
                background: rgba(255, 255, 255, 0.95);
                padding: 48px 42px;
                border-radius: 24px;
                box-shadow: 0 20px 40px rgba(169, 132, 103, 0.12);
                backdrop-filter: blur(10px);
                border: 1px solid rgba(226, 228, 210, 0.4);
                width: 100%;
            }
            h1 { 
                text-align: center; 
                margin: 0 0 12px 0; 
                font-size: 30px; 
                font-weight: 600;
                color: #6a6554;
                letter-spacing: -0.5px;
            }
            .subtitle {
                text-align: center;
                color: #6a6554;
                font-size: 16px;
                margin-bottom: 36px;
                font-weight: 400;
                line-height: 1.6;
            }
            .form-group { 
                margin: 24px 0; 
            }
            label { 
                display: block; 
                margin-bottom: 10px; 
                font-weight: 500;
                color: #6a6554;
                font-size: 15px;
            }
            input { 
                width: 100%; 
                padding: 16px 18px; 
                border: 2px solid #6a6554;
                border-radius: 14px;
                box-sizing: border-box;
                font-size: 16px;
                font-family: inherit;
                transition: all 0.2s ease;
                background: white;
            }
            input:focus {
                outline: none;
                border-color: #6a6554;
                background: white;
                box-shadow: 0 0 0 3px rgba(106, 101, 84, 0.15);
            }
            input::placeholder {
                color: #c5bb9a;
                font-weight: 400;
            }
            button { 
                background: #9a9174;
                color: white; 
                padding: 18px 28px; 
                border: none; 
                border-radius: 14px;
                cursor: pointer; 
                width: 100%;
                font-size: 17px;
                font-weight: 500;
                margin-top: 12px;
                transition: all 0.2s ease;
                font-family: inherit;
            }
            button:hover { 
                background: #87825f;
                transform: translateY(-1px);
                box-shadow: 0 10px 25px rgba(154, 145, 116, 0.3);
            }
            button:active {
                transform: translateY(0);
            }
            .result { 
                margin-top: 28px; 
                padding: 18px 22px; 
                border-radius: 14px; 
                font-size: 15px;
                line-height: 1.6;
            }
            .success { 
                background: rgba(108, 117, 39, 0.12); 
                color: #5a6227; 
                border: 1px solid rgba(108, 117, 39, 0.25);
            }
            .error { 
                background: rgba(169, 132, 103, 0.12); 
                color: #8b5a3c; 
                border: 1px solid rgba(169, 132, 103, 0.25);
            }
            .link {
                text-align: center;
                margin-top: 28px;
            }
            .link a {
                color: #a98467;
                text-decoration: none;
                font-size: 15px;
                font-weight: 500;
                transition: color 0.2s ease;
            }
            .link a:hover {
                color: #95744e;
                text-decoration: underline;
            }

            .token-code {
                background: #f8f9fa !important;
                padding: 16px !important;
                display: block !important;
                margin: 10px 0 !important;
                word-break: break-all !important;
                border-radius: 8px !important;
                border: 1px solid #e9ecef !important;
                font-family: 'Monaco', 'Menlo', 'Ubuntu Mono', monospace !important;
                font-size: 14px !important;
                line-height: 1.4 !important;
            }

            
            /* 移动端响应式设计 - 优化不同设备兼容性 */
            
            /* 大屏手机和小平板 (769px - 1024px) */
            @media (max-width: 1024px) and (min-width: 769px) {
                body {
                    max-width: 520px;
                    margin: 30px auto;
                    padding: 20px;
                }
                .container {
                    padding: 40px 36px;
                }
            }
            
            /* 中等屏幕手机 (481px - 768px) */
            @media (max-width: 768px) and (min-width: 481px) {
                body {
                    margin: 20px auto;
                    padding: 16px;
                    max-width: 100%;
                }
                .container {
                    padding: 32px 24px;
                    border-radius: 16px;
                    box-shadow: 0 10px 25px rgba(169, 132, 103, 0.15);
                }
                h1 {
                    font-size: 26px;
                    margin-bottom: 8px;
                }
                .subtitle {
                    font-size: 15px;
                    margin-bottom: 28px;
                }
                input {
                    padding: 14px 16px;
                    font-size: 16px; /* 防止iOS缩放 */
                }
                button {
                    padding: 16px 24px;
                    font-size: 16px;
                }
                .token-code {
                    padding: 12px !important;
                    font-size: 13px !important;
                    word-break: break-all !important;
                    overflow-wrap: break-word !important;
                }
            }
            
            /* 小屏幕手机 (321px - 480px) */
            @media (max-width: 480px) and (min-width: 321px) {
                body {
                    margin: 10px auto;
                    padding: 12px;
                }
                .container {
                    padding: 24px 20px;
                }
                h1 {
                    font-size: 24px;
                }
                .form-group {
                    margin: 20px 0;
                }
                .token-code {
                    font-size: 12px !important;
                    padding: 10px !important;
                }
            }
            
            /* 超小屏幕手机 (≤320px) - iPhone SE第一代等 */
            @media (max-width: 320px) {
                body {
                    margin: 8px auto;
                    padding: 8px;
                }
                .container {
                    padding: 20px 16px;
                    border-radius: 12px;
                }
                h1 {
                    font-size: 22px;
                    line-height: 1.2;
                }
                .subtitle {
                    font-size: 14px;
                    margin-bottom: 24px;
                }
                input {
                    padding: 12px 14px;
                    font-size: 16px;
                }
                button {
                    padding: 14px 20px;
                    font-size: 15px;
                }
                .token-code {
                    font-size: 11px !important;
                    padding: 8px !important;
                    line-height: 1.3 !important;
                }
                .form-group {
                    margin: 16px 0;
                }
            }
            

            
            /* 横屏模式优化 */
            @media (max-height: 500px) and (orientation: landscape) {
                body {
                    margin: 5px auto;
                    padding: 8px;
                }
                .container {
                    padding: 16px 20px;
                }
                h1 {
                    font-size: 20px;
                    margin-bottom: 6px;
                }
                .subtitle {
                    font-size: 13px;
                    margin-bottom: 16px;
                }
                .form-group {
                    margin: 12px 0;
                }
            }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🍽 注册 </h1>
            <p class="subtitle">注册后获取专属 Token，用于自动保存菜谱的快捷指令</p>
            
            <form id="registerForm">
                <div class="form-group">
                    <label for="name">你的名字:</label>
                    <input type="text" id="name" name="name" required placeholder="请输入你的昵称">
                </div>
                <div class="form-group">
                    <label for="wechat_id">你的微信号:</label>
                    <input type="text" id="wechat_id" name="wechat_id" required placeholder="请输入你的微信号，仅用于核实社群成员身份">
                </div>

                <button type="submit">注册并获取 Token</button>
            </form>
            
            <div id="result" style="display: none;"></div>
            
            <div class="link">
                <a href="/usage">已有Token? 查看使用情况</a>
                <span style="margin: 0 12px; color: #c5bb9a;">|</span>
                <a href="/">回到主页</a>
            </div>
        </div>
        
        <script>
            document.getElementById('registerForm').addEventListener('submit', async (e) => {
                e.preventDefault();
                const formData = new FormData(e.target);
                const data = Object.fromEntries(formData);
                
                const resultDiv = document.getElementById('result');
                resultDiv.innerHTML = '<p>处理中...</p>';
                resultDiv.style.display = 'block';
                
                try {
                    const response = await fetch('/register', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify(data)
                    });
                    const result = await response.json();
                    
                    if (response.ok) {
                        resultDiv.className = 'result success';
                        resultDiv.innerHTML = 
                            `<h3>🎉 注册成功！</h3>
                             <p><strong>你的 Token:</strong></p>
                             <code class="token-code">${result.token}</code>
                             <p><strong>使用次数限制:</strong> ${result.max_usage}</p>
                             <p><strong>⚠️ 重要提醒:</strong> 请立即复制并保存好你的 Token，这是你唯一的访问凭证，页面刷新后将无法再次查看。</p>`;
                        document.getElementById('registerForm').style.display = 'none';
                    } else {
                        resultDiv.className = 'result error';
                        resultDiv.innerHTML = 
                            `<h3>❌ 注册失败</h3><p>${result.detail}</p>`;
                    }
                } catch (error) {
                    resultDiv.className = 'result error';
                    resultDiv.innerHTML = 
                        `<h3>❌ 网络错误</h3><p>${error.message}</p>`;
                }
            });
            

        </script>

    </body>
    </html>
    """
    return HTMLResponse(content=html_content)


@APP.post("/register")
async def register_user(request: UserRegistrationRequest) -> Dict[str, Any]:
    """用户注册并获取 token"""
    try:
        # 检查必填字段
        if not request.name.strip():
            raise HTTPException(status_code=400, detail="Name is required")
        if not request.wechat_id.strip():
            raise HTTPException(status_code=400, detail="WeChat ID is required")
        
        # 为用户创建 token
        token = usage_tracker.create_token_for_user(
            user_name=request.name,
            wechat_id=request.wechat_id,
            max_usage=50  # 新用户默认 50 次使用
        )
        
        LOGGER.info(f"User registered successfully: {request.name}")
        
        return {
            "status": "success",
            "message": "Registration successful",
            "token": token,
            "max_usage": 50
        }
    except Exception as e:
        LOGGER.error(f"User registration failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@APP.get("/register/xhs", response_class=HTMLResponse)
async def xhs_registration_page():
    """小红书用户注册页面"""
    html_content = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Flavr - 小红书用户注册</title>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600&display=swap');
            
            /* CSS重置 - 确保跨平台一致性 */
            * {
                box-sizing: border-box;
                margin: 0;
                padding: 0;
            }
            
            html {
                font-size: 16px !important;
                -webkit-text-size-adjust: 100% !important;
                -ms-text-size-adjust: 100% !important;
            }
            
            body { 
                font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important; 
                max-width: 480px !important; 
                margin: 40px auto !important; 
                padding: 24px !important; 
                background: linear-gradient(135deg, #ffebee 0%, #fce4ec 100%) !important;
                min-height: 100vh !important;
                display: flex !important;
                align-items: center !important;
                justify-content: center !important;
                font-size: 16px !important;
                line-height: 1.5 !important;
            }
            .container {
                background: rgba(255, 255, 255, 0.95);
                padding: 48px 42px;
                border-radius: 24px;
                box-shadow: 0 20px 40px rgba(233, 30, 99, 0.12);
                backdrop-filter: blur(10px);
                border: 1px solid rgba(252, 228, 236, 0.4);
                width: 100%;
            }
            h1 { 
                text-align: center; 
                margin: 0 0 12px 0; 
                font-size: 30px; 
                font-weight: 600;
                color: #c2185b;
                letter-spacing: -0.5px;
            }
            .subtitle {
                text-align: center;
                color: #c2185b;
                font-size: 16px;
                margin-bottom: 36px;
                font-weight: 400;
                line-height: 1.6;
            }
            .form-group { 
                margin: 24px 0; 
            }
            label { 
                display: block; 
                margin-bottom: 10px; 
                font-weight: 500;
                color: #c2185b;
                font-size: 15px;
            }
            input, select { 
                width: 100%; 
                padding: 16px 18px; 
                border: 2px solid #c2185b;
                border-radius: 14px;
                box-sizing: border-box;
                font-size: 16px;
                font-family: inherit;
                transition: all 0.2s ease;
                background: white;
            }
            input:focus, select:focus {
                outline: none;
                border-color: #c2185b;
                background: white;
                box-shadow: 0 0 0 3px rgba(194, 24, 91, 0.15);
            }
            input::placeholder {
                color: #f8bbd9;
                font-weight: 400;
            }
            button { 
                background: #e91e63;
                color: white; 
                padding: 18px 28px; 
                border: none; 
                border-radius: 14px;
                cursor: pointer; 
                width: 100%;
                font-size: 17px;
                font-weight: 500;
                margin-top: 12px;
                transition: all 0.2s ease;
                font-family: inherit;
            }
            button:hover { 
                background: #c2185b;
                transform: translateY(-1px);
                box-shadow: 0 10px 25px rgba(233, 30, 99, 0.3);
            }
            button:active {
                transform: translateY(0);
            }
            .result { 
                margin-top: 28px; 
                padding: 18px 22px; 
                border-radius: 14px; 
                font-size: 15px;
                line-height: 1.6;
            }
            .success { 
                background: rgba(76, 175, 80, 0.12); 
                color: #388e3c; 
                border: 1px solid rgba(76, 175, 80, 0.25);
            }
            .error { 
                background: rgba(244, 67, 54, 0.12); 
                color: #d32f2f; 
                border: 1px solid rgba(244, 67, 54, 0.25);
            }
            .link {
                text-align: center;
                margin-top: 28px;
            }
            .link a {
                color: #e91e63;
                text-decoration: none;
                font-size: 15px;
                font-weight: 500;
                transition: color 0.2s ease;
            }
            .link a:hover {
                color: #c2185b;
                text-decoration: underline;
            }
            .token-code {
                background: #f8f9fa !important;
                padding: 16px !important;
                display: block !important;
                margin: 10px 0 !important;
                word-break: break-all !important;
                border-radius: 8px !important;
                border: 1px solid #e9ecef !important;
                font-family: 'Monaco', 'Menlo', 'Ubuntu Mono', monospace !important;
                font-size: 14px !important;
                line-height: 1.4 !important;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>📱 小红书用户注册</h1>
            <p class="subtitle">购买套餐后注册获取专属 Token</p>
            
            <form id="registerForm">
                <div class="form-group">
                    <label for="name">你的名字:</label>
                    <input type="text" id="name" name="name" required placeholder="请输入你的昵称">
                </div>
                <div class="form-group">
                    <label for="order_id">订单ID:</label>
                    <input type="text" id="order_id" name="order_id" required placeholder="请输入小红书订单ID">
                </div>
                <div class="form-group">
                    <label for="package_type">套餐类型:</label>
                    <select id="package_type" name="package_type" required>
                        <option value="">请选择套餐类型</option>
                        <option value="trial_5">试用套餐 (5次)</option>
                        <option value="basic_30">基础套餐 (30次)</option>
                        <option value="premium_500">高级套餐 (500次)</option>
                    </select>
                </div>

                <button type="submit">注册并获取 Token</button>
            </form>
            
            <div id="result" style="display: none;"></div>
            
            <div class="link">
                <a href="/register">普通用户注册</a>
                <span style="margin: 0 12px; color: #f8bbd9;">|</span>
                <a href="/usage">查看使用情况</a>
                <span style="margin: 0 12px; color: #f8bbd9;">|</span>
                <a href="/">回到主页</a>
            </div>
        </div>
        
        <script>
            document.getElementById('registerForm').addEventListener('submit', async (e) => {
                e.preventDefault();
                const formData = new FormData(e.target);
                const data = Object.fromEntries(formData);
                
                const resultDiv = document.getElementById('result');
                resultDiv.innerHTML = '<p>处理中...</p>';
                resultDiv.style.display = 'block';
                
                try {
                    const response = await fetch('/register/xhs', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify(data)
                    });
                    const result = await response.json();
                    
                    if (response.ok) {
                        resultDiv.className = 'result success';
                        resultDiv.innerHTML = 
                            `<h3>🎉 注册成功！</h3>
                             <p><strong>你的 Token:</strong></p>
                             <code class="token-code">${result.token}</code>
                             <p><strong>套餐类型:</strong> ${result.package_name}</p>
                             <p><strong>使用次数限制:</strong> ${result.max_usage}</p>
                             <p><strong>订单ID:</strong> ${result.order_id}</p>
                             <p><strong>⚠️ 重要提醒:</strong> 请立即复制并保存好你的 Token，这是你唯一的访问凭证，页面刷新后将无法再次查看。</p>`;
                        document.getElementById('registerForm').style.display = 'none';
                    } else {
                        resultDiv.className = 'result error';
                        resultDiv.innerHTML = 
                            `<h3>❌ 注册失败</h3><p>${result.detail}</p>`;
                    }
                } catch (error) {
                    resultDiv.className = 'result error';
                    resultDiv.innerHTML = 
                        `<h3>❌ 网络错误</h3><p>${error.message}</p>`;
                }
            });
        </script>

    </body>
    </html>
    """
    return HTMLResponse(content=html_content)


@APP.get("/usage/xhs", response_class=HTMLResponse)
async def xhs_usage_check_page():
    """XHS用户专用的Token使用情况查询页面"""
    html_content = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Flavr - 使用情况查询</title>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600&display=swap');
            
            body { 
                font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; 
                max-width: 480px; 
                margin: 40px auto; 
                padding: 24px; 
                background: linear-gradient(135deg, #ffebee 0%, #fce4ec 100%);
                min-height: 100vh;
                display: flex;
                align-items: center;
                justify-content: center;
            }
            .container {
                background: rgba(255, 255, 255, 0.95);
                padding: 48px 42px;
                border-radius: 24px;
                box-shadow: 0 20px 40px rgba(233, 30, 99, 0.12);
                backdrop-filter: blur(10px);
                border: 1px solid rgba(252, 228, 236, 0.4);
                width: 100%;
            }
            h1 { 
                text-align: center; 
                margin: 0 0 12px 0; 
                font-size: 32px; 
                font-weight: 600;
                color: #c2185b;
                letter-spacing: -0.5px;
            }
            .subtitle {
                text-align: center;
                color: #c2185b;
                font-size: 16px;
                margin-bottom: 36px;
                font-weight: 400;
                line-height: 1.6;
            }
            .form-group { 
                margin: 24px 0; 
            }
            label { 
                display: block; 
                margin-bottom: 10px; 
                font-weight: 500;
                color: #c2185b;
                font-size: 15px;
            }
            input { 
                width: 100%; 
                padding: 16px 18px; 
                border: 2px solid #c2185b;
                border-radius: 14px;
                box-sizing: border-box;
                font-size: 16px;
                font-family: inherit;
                transition: all 0.2s ease;
                background: white;
            }
            input:focus {
                outline: none;
                border-color: #c2185b;
                background: white;
                box-shadow: 0 0 0 3px rgba(194, 24, 91, 0.15);
            }
            input::placeholder {
                color: #f8bbd9;
                font-weight: 400;
            }
            button { 
                background: #e91e63;
                color: white; 
                padding: 18px 28px; 
                border: none; 
                border-radius: 14px;
                cursor: pointer; 
                width: 100%;
                font-size: 17px;
                font-weight: 500;
                margin-top: 12px;
                transition: all 0.2s ease;
                font-family: inherit;
            }
            button:hover { 
                background: #c2185b;
                transform: translateY(-1px);
                box-shadow: 0 10px 25px rgba(233, 30, 99, 0.3);
            }
            button:active {
                transform: translateY(0);
            }
            .result { 
                margin-top: 28px; 
                padding: 18px 22px; 
                border-radius: 14px; 
                font-size: 15px;
                line-height: 1.6;
            }
            .success { 
                background: rgba(76, 175, 80, 0.12); 
                color: #388e3c; 
                border: 1px solid rgba(76, 175, 80, 0.25);
            }
            .error { 
                background: rgba(244, 67, 54, 0.12); 
                color: #d32f2f; 
                border: 1px solid rgba(244, 67, 54, 0.25);
            }
            .usage-info {
                background: rgba(252, 228, 236, 0.15);
                border: 1px solid rgba(252, 228, 236, 0.3);
                color: #c2185b;
                padding: 22px;
                border-radius: 18px;
                margin: 22px 0;
            }
            .usage-info p {
                margin: 10px 0;
                font-size: 15px;
            }
            .usage-info strong {
                color: #c2185b;
                font-weight: 600;
            }
            .link {
                text-align: center;
                margin-top: 28px;
            }
            .link a {
                color: #e91e63;
                text-decoration: none;
                font-size: 15px;
                font-weight: 500;
                transition: color 0.2s ease;
            }
            .link a:hover {
                color: #c2185b;
                text-decoration: underline;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>📱 小红书用户查询</h1>
            <p class="subtitle">输入你的Token查看剩余使用次数</p>
            
            <form id="usageForm">
                <div class="form-group">
                    <label for="token">你的Token:</label>
                    <input type="text" id="token" name="token" required placeholder="请输入你的Token">
                </div>
                <button type="submit">查询使用情况</button>
            </form>
            
            <div id="result" style="display: none;"></div>
            
            <div class="link">
                <a href="/">回到主页</a>
            </div>
        </div>
        
        <script>
            document.getElementById('usageForm').addEventListener('submit', async (e) => {
                e.preventDefault();
                const formData = new FormData(e.target);
                const token = formData.get('token');
                
                const resultDiv = document.getElementById('result');
                resultDiv.innerHTML = '<p>查询中...</p>';
                resultDiv.style.display = 'block';
                
                try {
                    const response = await fetch(`/token/usage/${token}`);
                    const result = await response.json();
                    
                    if (response.ok) {
                        const remaining = result.max_usage - result.total_usage;
                        
                        resultDiv.className = 'result success';
                        resultDiv.innerHTML = `
                            <h3>📊 使用情况</h3>
                            <div class="usage-info">
                                <p><strong>已使用:</strong> ${result.total_usage} 次</p>
                                <p><strong>总限额:</strong> ${result.max_usage} 次</p>
                                <p><strong>剩余:</strong> ${remaining} 次</p>
                                ${result.last_used ? `<p><strong>上次使用:</strong> ${new Date(result.last_used).toLocaleString('zh-CN')}</p>` : ''}
                                <p><strong>创建时间:</strong> ${new Date(result.created_at).toLocaleString('zh-CN')}</p>
                            </div>
                        `;
                    } else {
                        resultDiv.className = 'result error';
                        resultDiv.innerHTML = 
                            `<h3>❌ 查询失败</h3><p>${result.detail}</p>`;
                    }
                } catch (error) {
                    resultDiv.className = 'result error';
                    resultDiv.innerHTML = 
                        `<h3>❌ 网络错误</h3><p>${error.message}</p>`;
                }
            });
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content)


@APP.get("/usage", response_class=HTMLResponse)
async def usage_check_page():
    """Token使用情况查询页面"""
    html_content = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Flavr - 使用情况查询</title>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600&display=swap');
            
            body { 
                font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; 
                max-width: 480px; 
                margin: 40px auto; 
                padding: 24px; 
                background: linear-gradient(135deg, #e9edc9 0%, #e2e4d2 100%);
                min-height: 100vh;
                display: flex;
                align-items: center;
                justify-content: center;
            }
            .container {
                background: rgba(255, 255, 255, 0.95);
                padding: 48px 42px;
                border-radius: 24px;
                box-shadow: 0 20px 40px rgba(169, 132, 103, 0.12);
                backdrop-filter: blur(10px);
                border: 1px solid rgba(226, 228, 210, 0.4);
                width: 100%;
            }
            h1 { 
                text-align: center; 
                margin: 0 0 12px 0; 
                font-size: 32px; 
                font-weight: 600;
                color: #6a6554;
                letter-spacing: -0.5px;
            }
            .subtitle {
                text-align: center;
                color: #6a6554;
                font-size: 16px;
                margin-bottom: 36px;
                font-weight: 400;
                line-height: 1.6;
            }
            .form-group { 
                margin: 24px 0; 
            }
            label { 
                display: block; 
                margin-bottom: 10px; 
                font-weight: 500;
                color: #6a6554;
                font-size: 15px;
            }
            input { 
                width: 100%; 
                padding: 16px 18px; 
                border: 2px solid #6a6554;
                border-radius: 14px;
                box-sizing: border-box;
                font-size: 16px;
                font-family: inherit;
                transition: all 0.2s ease;
                background: white;
            }
            input:focus {
                outline: none;
                border-color: #6a6554;
                background: white;
                box-shadow: 0 0 0 3px rgba(106, 101, 84, 0.15);
            }
            input::placeholder {
                color: #c5bb9a;
                font-weight: 400;
            }
            button { 
                background: #97a272;
                color: white; 
                padding: 18px 28px; 
                border: none; 
                border-radius: 14px;
                cursor: pointer; 
                width: 100%;
                font-size: 17px;
                font-weight: 500;
                margin-top: 12px;
                transition: all 0.2s ease;
                font-family: inherit;
            }
            button:hover { 
                background: #849261;
                transform: translateY(-1px);
                box-shadow: 0 10px 25px rgba(151, 162, 114, 0.3);
            }
            button:active {
                transform: translateY(0);
            }
            .result { 
                margin-top: 28px; 
                padding: 18px 22px; 
                border-radius: 14px; 
                font-size: 15px;
                line-height: 1.6;
            }
            .success { 
                background: rgba(108, 117, 39, 0.12); 
                color: #5a6227; 
                border: 1px solid rgba(108, 117, 39, 0.25);
            }
            .error { 
                background: rgba(169, 132, 103, 0.12); 
                color: #8b5a3c; 
                border: 1px solid rgba(169, 132, 103, 0.25);
            }
            .usage-info {
                background: rgba(226, 228, 210, 0.15);
                border: 1px solid rgba(226, 228, 210, 0.3);
                color: #6a6554;
                padding: 22px;
                border-radius: 18px;
                margin: 22px 0;
            }
            .usage-info p {
                margin: 10px 0;
                font-size: 15px;
            }
            .usage-info strong {
                color: #6a6554;
                font-weight: 600;
            }
            .progress-bar {
                width: 100%;
                height: 14px;
                background: rgba(226, 228, 210, 0.4);
                border-radius: 20px;
                overflow: hidden;
                margin: 16px 0;
            }
            .progress-fill {
                height: 100%;
                background: #97a272;
                transition: width 0.5s ease;
                border-radius: 20px;
            }
            .link {
                text-align: center;
                margin-top: 28px;
            }
            .link a {
                color: #97a272;
                text-decoration: none;
                font-size: 15px;
                font-weight: 500;
                transition: color 0.2s ease;
            }
            .link a:hover {
                color: #849261;
                text-decoration: underline;
            }
            
            /* 移动端响应式设计 - 优化不同设备兼容性 */
            
            /* 大屏手机和小平板 (769px - 1024px) */
            @media (max-width: 1024px) and (min-width: 769px) {
                body {
                    max-width: 520px;
                    margin: 30px auto;
                    padding: 20px;
                }
                .container {
                    padding: 40px 36px;
                }
            }
            
            /* 中等屏幕手机 (481px - 768px) */
            @media (max-width: 768px) and (min-width: 481px) {
                body {
                    margin: 20px auto;
                    padding: 16px;
                    max-width: 100%;
                }
                .container {
                    padding: 32px 24px;
                    border-radius: 16px;
                    box-shadow: 0 10px 25px rgba(169, 132, 103, 0.15);
                }
                h1 {
                    font-size: 28px;
                    margin-bottom: 8px;
                }
                .subtitle {
                    font-size: 15px;
                    margin-bottom: 28px;
                }
                input {
                    padding: 14px 16px;
                    font-size: 16px;
                }
                button {
                    padding: 16px 24px;
                    font-size: 16px;
                }
                .usage-info {
                    padding: 18px;
                    margin: 18px 0;
                }
                .usage-info p {
                    font-size: 14px;
                }
            }
            
            /* 小屏幕手机 (321px - 480px) */
            @media (max-width: 480px) and (min-width: 321px) {
                body {
                    margin: 10px auto;
                    padding: 12px;
                }
                .container {
                    padding: 24px 20px;
                }
                h1 {
                    font-size: 26px;
                }
                .form-group {
                    margin: 20px 0;
                }
                .usage-info {
                    padding: 16px;
                    margin: 16px 0;
                }
                .usage-info p {
                    font-size: 13px;
                    margin: 8px 0;
                }
            }
            
            /* 超小屏幕手机 (≤320px) - iPhone SE第一代等 */
            @media (max-width: 320px) {
                body {
                    margin: 8px auto;
                    padding: 8px;
                }
                .container {
                    padding: 20px 16px;
                    border-radius: 12px;
                }
                h1 {
                    font-size: 24px;
                    line-height: 1.2;
                }
                .subtitle {
                    font-size: 14px;
                    margin-bottom: 24px;
                }
                input {
                    padding: 12px 14px;
                    font-size: 16px;
                }
                button {
                    padding: 14px 20px;
                    font-size: 15px;
                }
                .form-group {
                    margin: 16px 0;
                }
                .usage-info {
                    padding: 14px;
                    margin: 14px 0;
                    border-radius: 12px;
                }
                .usage-info p {
                    font-size: 12px;
                    margin: 6px 0;
                }
                .progress-bar {
                    height: 12px;
                    margin: 12px 0;
                }
            }
            
            /* 横屏模式优化 */
            @media (max-height: 500px) and (orientation: landscape) {
                body {
                    margin: 5px auto;
                    padding: 8px;
                }
                .container {
                    padding: 16px 20px;
                }
                h1 {
                    font-size: 22px;
                    margin-bottom: 6px;
                }
                .subtitle {
                    font-size: 13px;
                    margin-bottom: 16px;
                }
                .form-group {
                    margin: 12px 0;
                }
                .usage-info {
                    padding: 12px;
                    margin: 12px 0;
                }
            }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>使用情况</h1>
            <p class="subtitle">输入你的Token查看剩余使用次数</p>
            
            <form id="usageForm">
                <div class="form-group">
                    <label for="token">你的Token:</label>
                    <input type="text" id="token" name="token" required placeholder="请输入你的Token">
                </div>
                <button type="submit">查询使用情况</button>
            </form>
            
            <div id="result" style="display: none;"></div>
            
            <div class="link">
                <a href="/register">还没有Token? 点击注册</a>
                <span style="margin: 0 12px; color: #97a272;">|</span>
                <a href="/">回到主页</a>
            </div>
        </div>
        
        <script>
            document.getElementById('usageForm').addEventListener('submit', async (e) => {
                e.preventDefault();
                const formData = new FormData(e.target);
                const token = formData.get('token');
                
                const resultDiv = document.getElementById('result');
                resultDiv.innerHTML = '<p>查询中...</p>';
                resultDiv.style.display = 'block';
                
                try {
                    const response = await fetch(`/token/usage/${token}`);
                    const result = await response.json();
                    
                    if (response.ok) {
                        const usedPercent = (result.total_usage / result.max_usage * 100).toFixed(1);
                        const remaining = result.max_usage - result.total_usage;
                        
                        resultDiv.className = 'result success';
                        resultDiv.innerHTML = `
                            <h3>📊 使用情况</h3>
                            <div class="usage-info">
                                <p><strong>已使用:</strong> ${result.total_usage} 次</p>
                                <p><strong>总限额:</strong> ${result.max_usage} 次</p>
                                <p><strong>剩余:</strong> ${remaining} 次</p>
                                ${result.last_used ? `<p><strong>上次使用:</strong> ${new Date(result.last_used).toLocaleString('zh-CN')}</p>` : ''}
                                <p><strong>创建时间:</strong> ${new Date(result.created_at).toLocaleString('zh-CN')}</p>
                            </div>
                        `;
                    } else {
                        resultDiv.className = 'result error';
                        resultDiv.innerHTML = 
                            `<h3>❌ 查询失败</h3><p>${result.detail}</p>`;
                    }
                } catch (error) {
                    resultDiv.className = 'result error';
                    resultDiv.innerHTML = 
                        `<h3>❌ 网络错误</h3><p>${error.message}</p>`;
                }
            });
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("api_service.app:APP", host="0.0.0.0", port=8000, reload=True) 