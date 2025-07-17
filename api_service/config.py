import os
import logging
from pathlib import Path
from dotenv import load_dotenv

LOGGER = logging.getLogger(__name__)
ROOT_DIR = Path(__file__).parents[1]  # 指向 notion_recipe 目录


def load_environment():
    """加载环境变量"""
    env_file = ROOT_DIR / ".env"

    # 总是尝试加载 .env 文件（如果存在的话）
    if env_file.exists():
        LOGGER.info(f"Loading environment variables from {env_file}")
        load_dotenv(env_file)
    else:
        LOGGER.info("No .env file found, using environment variables")


# 在模块导入时执行
load_environment()
