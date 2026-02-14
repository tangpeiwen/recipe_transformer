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
        self.users_collection = self.db.users  # 新增用户信息集合
        self.database_usage_collection = self.db.database_usage  # database_id 使用记录集合
        
        # 创建索引以提高查询性能（如果已存在则跳过）
        try:
            self.tokens_collection.create_index("token", unique=True)
        except Exception as e:
            LOGGER.debug(f"Token index may already exist: {e}")
            
        try:
            self.users_collection.create_index("token", unique=True)
        except Exception as e:
            LOGGER.debug(f"User token index may already exist: {e}")
            
        try:
            self.users_collection.create_index("wechat_id", unique=True, sparse=True)
        except Exception as e:
            LOGGER.debug(f"WeChat ID index may already exist: {e}")
            
        try:
            self.database_usage_collection.create_index("database_id", unique=True)
        except Exception as e:
            LOGGER.debug(f"Database ID index may already exist: {e}")
        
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
    
    def create_token_for_user(self, user_name: str, wechat_id: str, secret_code: str, max_usage: int = 50) -> str:
        """为用户创建 token 并记录用户信息"""
        token = secrets.token_urlsafe(16)
        
        user_doc = {
            "name": user_name,
            "wechat_id": wechat_id,
            "secret_code": secret_code,
            "token": token,
            "max_usage": max_usage,
            "total_usage": 0,
            "created_at": datetime.now(),
            "last_used": None,
            "status": "active"
        }
        
        try:
            # 检查微信号是否已存在
            existing_user = self.users_collection.find_one({"wechat_id": wechat_id})
            if existing_user:
                LOGGER.warning(f"WeChat ID already exists: {wechat_id}")
                return existing_user["token"]
            
            # 同时创建用户记录和token记录
            self.users_collection.insert_one(user_doc)
            
            # 也在tokens集合中创建记录，保持兼容性
            token_doc = {
                "token": token,
                "max_usage": max_usage,
                "total_usage": 0,
                "created_at": datetime.now(),
                "last_used": None,
                "user_name": user_name
            }
            self.tokens_collection.insert_one(token_doc)
            
            LOGGER.info(f"Created new token for user: {user_name}")
            return token
        except Exception as e:
            LOGGER.error(f"Error creating token for user: {e}")
            raise
    
    def create_token_for_xhs_user(self, user_name: str, order_id: str, package_type: str) -> str:
        """为小红书用户创建 token"""
        token = secrets.token_urlsafe(16)
        
        # 根据套餐类型设置使用次数
        package_config = {
            "basic_30": 30,
            "premium_500": 500,
            "trial_5": 5  # 试用套餐
        }
        max_usage = package_config.get(package_type, 30)
        
        user_doc = {
            "name": user_name,
            "order_id": order_id,  # 用订单ID替代微信号
            "package_type": package_type,
            "token": token,
            "max_usage": max_usage,
            "total_usage": 0,
            "created_at": datetime.now(),
            "last_used": None,
            "status": "active",
            "user_type": "xiaohongshu"
        }
        
        try:
            # 检查订单ID是否已存在
            existing_user = self.users_collection.find_one({"order_id": order_id})
            if existing_user:
                LOGGER.warning(f"Order ID already exists: {order_id}")
                return existing_user["token"]
            
            # 创建用户记录和token记录
            self.users_collection.insert_one(user_doc)
            
            token_doc = {
                "token": token,
                "max_usage": max_usage,
                "total_usage": 0,
                "created_at": datetime.now(),
                "last_used": None,
                "user_name": user_name,
                "order_id": order_id
            }
            self.tokens_collection.insert_one(token_doc)
            
            LOGGER.info(f"Created new token for XHS user: {user_name} (Order: {order_id})")
            return token
        except Exception as e:
            LOGGER.error(f"Error creating token for XHS user: {e}")
            raise
    
    def add_usage_to_token(self, token: str, additional_usage: int) -> bool:
        """为现有token增加使用次数（用于续费）"""
        try:
            # 更新users集合
            user_result = self.users_collection.update_one(
                {"token": token},
                {"$inc": {"max_usage": additional_usage}}
            )
            
            # 更新tokens集合
            token_result = self.tokens_collection.update_one(
                {"token": token},
                {"$inc": {"max_usage": additional_usage}}
            )
            
            if user_result.modified_count > 0 and token_result.modified_count > 0:
                LOGGER.info(f"Added {additional_usage} usage to token: {token}")
                return True
            else:
                LOGGER.warning(f"Failed to add usage to token: {token}")
                return False
        except Exception as e:
            LOGGER.error(f"Error adding usage to token: {e}")
            return False
    
    def get_user_by_token(self, token: str) -> Optional[dict]:
        """根据token获取用户信息"""
        try:
            user_doc = self.users_collection.find_one({"token": token})
            if user_doc:
                user_doc.pop('_id', None)
            return user_doc
        except Exception as e:
            LOGGER.error(f"Error getting user by token: {e}")
            return None
    
    def get_user_by_wechat(self, wechat_id: str) -> Optional[dict]:
        """根据微信号获取用户信息"""
        try:
            user_doc = self.users_collection.find_one({"wechat_id": wechat_id})
            if user_doc:
                user_doc.pop('_id', None)
            return user_doc
        except Exception as e:
            LOGGER.error(f"Error getting user by wechat: {e}")
            return None

    def check_database_usage(self, database_id: str, max_usage: int = 50) -> bool:
        """检查并增加基于 database_id 的使用次数
        
        Args:
            database_id: Notion 数据库 ID
            max_usage: 最大使用次数，默认 50
            
        Returns:
            bool: 如果可以使用返回 True，超过限制返回 False
        """
        try:
            # 查找 database_id 记录
            db_doc = self.database_usage_collection.find_one({"database_id": database_id})
            
            if not db_doc:
                # 首次使用，创建记录
                new_doc = {
                    "database_id": database_id,
                    "max_usage": max_usage,
                    "total_usage": 1,
                    "created_at": datetime.now(),
                    "last_used": datetime.now()
                }
                self.database_usage_collection.insert_one(new_doc)
                LOGGER.info(f"Created new database usage record: {database_id}")
                return True
            
            # 检查使用限制
            if db_doc["total_usage"] >= db_doc["max_usage"]:
                LOGGER.warning(f"Database usage limit exceeded: {database_id} ({db_doc['total_usage']}/{db_doc['max_usage']})")
                return False
            
            # 更新使用次数
            self.database_usage_collection.update_one(
                {"database_id": database_id},
                {
                    "$inc": {"total_usage": 1},
                    "$set": {"last_used": datetime.now()}
                }
            )
            
            LOGGER.info(f"Database usage updated: {database_id} ({db_doc['total_usage'] + 1}/{db_doc['max_usage']})")
            return True
            
        except Exception as e:
            LOGGER.error(f"Error checking database usage: {e}")
            return False

    def close(self):
        """关闭数据库连接"""
        self.client.close()
