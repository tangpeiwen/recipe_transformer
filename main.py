"""
主入口文件
- 本地开发: python main.py (使用 uvicorn)
- Vercel 部署: 自动使用 app 对象
"""
from api_service.app import APP

# Vercel 会自动识别这个 app 对象
app = APP

# 本地开发入口
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api_service.app:APP", host="0.0.0.0", port=8000, reload=True)