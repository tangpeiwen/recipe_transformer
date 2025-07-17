# API 服务文档

## 项目结构

notion_recipe/
└── api_service/
├── app.py # 主应用入口
├── transform_recipe.py # 食谱转换逻辑
├── sources/
│ └── youtube.py # YouTube API 集成
└── utils/
├── claude_api.py # Claude API 集成
├── deepseek_api.py # DeepSeek API 集成
├── image_processing.py # 图片处理工具
├── notion_utils.py # Notion API 工具
├── recipe_processor.py # 食谱处理器
├── recipe_processor_ds.py # DeepSeek 食谱处理器
├── usage_tracker.py # 使用量追踪器
└── init.py # 工具包初始化

### 主要功能
- 食谱内容处理与转换
- Notion 数据库集成
- 图片处理与存储
- 多 AI 模型集成（Claude、DeepSeek）
- 使用量追踪与限制

### 核心 API 端点

#### 1. 食谱处理接口
- **路径**: `/recipe`
- **方法**: POST
- **请求体**:
  ```json
  {
    "pasted_text": "食谱内容文本",
    "notion_api_key": "Notion API 密钥",
    "database_id": "Notion 数据库 ID"
  }
  ```
- **响应**:
  ```json
  {
    "status": "success",
    "message": "Recipe processing started in background"
  }
  ```

#### 2. Token 管理接口
- **创建 Token**
  - 路径: `/admin/create_token`
  - 方法: POST
  - 参数: `max_usage` (默认 100)
  - 返回: Token 和最大使用次数

- **查询使用情况**
  - 路径: `/token/usage/{token}`
  - 方法: GET
  - 返回: Token 使用详情

### 工具模块说明

#### 1. AI 模型集成
- `claude_api.py`: Claude API 调用封装
- `deepseek_api.py`: DeepSeek API 调用封装

#### 2. 数据处理
- `recipe_processor.py`: 基础食谱处理逻辑
- `recipe_processor_ds.py`: DeepSeek 模型食谱处理逻辑

#### 3. 图片处理
- `image_processing.py`: 图片上传、处理工具

#### 4. Notion 集成
- `notion_utils.py`: Notion API 操作封装

#### 5. 使用量管理
- `usage_tracker.py`: Token 使用量追踪与管理

## 环境变量要求
- `ANTHROPIC_API_KEY`: Claude API 密钥
- `DEEPSEEK_API_KEY`: DeepSeek API 密钥
- `NOTION_API_KEY_peiwen`: Notion API 密钥
- `YOUTUBE_API_KEY`: YouTube API 密钥

## 部署说明
- 使用 FastAPI 框架
- 默认运行在 8000 端口
- 支持后台任务处理
- 包含使用量限制机制