from pymongo import MongoClient
from datetime import datetime
import os
import secrets
from typing import Optional
import logging

LOGGER = logging.getLogger(__name__)

class UsageTracker:
    def __init__(self):
        # MongoDB Atlas 连接字符串格式
        mongodb_uri = os.getenv("MONGODB_URI")
        if not mongodb_uri:
            raise ValueError("MONGODB_URI environment variable is required")
        
        self.client = MongoClient(mongodb_uri)
        self.db = self.client.recipe_db  # 数据库名称
        self.tokens_collection = self.db.tokens  # 集合名称（相当于表）
        
        # 创建索引以提高查询性能
        self.tokens_collection.create_index("token", unique=True)
        
    def create_token(self, max_usage: int = 100) -> str:
        """创建新的 token"""
        token = secrets.token_urlsafe(16)
        
        token_doc = {
            "token": token,
            "max_usage": max_usage,
            "total_usage": 0,
            "created_at": datetime.now(),
            "last_used": None
        }
        
        try:
            self.tokens_collection.insert_one(token_doc)
            LOGGER.info(f"Created new token: {token}")
            return token
        except Exception as e:
            LOGGER.error(f"Error creating token: {e}")
            raise
    
    def check_token_usage(self, token: str) -> bool:
        """检查并增加 token 使用次数"""
        try:
            # 查找 token
            token_doc = self.tokens_collection.find_one({"token": token})
            
            if not token_doc:
                LOGGER.warning(f"Token not found: {token}")
                return False
            
            # 检查使用限制
            if token_doc["total_usage"] >= token_doc["max_usage"]:
                LOGGER.warning(f"Token usage limit exceeded: {token}")
                return False
            
            # 更新使用次数
            self.tokens_collection.update_one(
                {"token": token},
                {
                    "$inc": {"total_usage": 1},
                    "$set": {"last_used": datetime.now()}
                }
            )
            
            LOGGER.info(f"Token usage updated: {token}")
            return True
            
        except Exception as e:
            LOGGER.error(f"Error checking token usage: {e}")
            return False
    
    def get_token_usage(self, token: str) -> Optional[dict]:
        """获取 token 使用情况"""
        try:
            token_doc = self.tokens_collection.find_one({"token": token})
            if not token_doc:
                return None
            
            # 移除 MongoDB 的 _id 字段
            token_doc.pop('_id', None)
            return token_doc
            
        except Exception as e:
            LOGGER.error(f"Error getting token usage: {e}")
            return None
    
    def close(self):
        """关闭数据库连接"""
        self.client.close()
