from typing import Optional
import logging
import re

from .base import ContentSource
from .wechat import WechatSource
from .xhs import XiaohongshuSource
from .douban import DoubanSource
from .youtube import YouTubeSource
from .xiachufang import XiachufangSource
from .plain_text import PlainTextSource

LOGGER = logging.getLogger(__name__)


class ContentSourceFactory:
    @staticmethod
    def create_source(text: str) -> Optional[ContentSource]:
        """根据输入文本创建对应的内容源处理器"""
        normalized_text = text.lower()

        if "mp.weixin" in normalized_text:
            LOGGER.info("Creating WechatSource")  # 添加日志
            return WechatSource()
        elif re.search(r"(xiaohongshu\.com|xhslink\.(?:com|cn))", normalized_text):
            LOGGER.info("Creating XiaohongshuSource")  # 添加日志
            return XiaohongshuSource()
        elif "douban" in normalized_text:
            LOGGER.info("Creating DoubanSource")  # 添加日志
            return DoubanSource()
        elif "youtube.com" in normalized_text or "youtu.be" in normalized_text:
            LOGGER.info("Creating YouTubeSource")
            return YouTubeSource()
        elif "xiachufang.com" in normalized_text:
            LOGGER.info("Creating XiachufangSource")
            return XiachufangSource()
        elif text.strip():
            LOGGER.info("Creating PlainTextSource")
            return PlainTextSource()
        LOGGER.warning(f"No matching source found for text: {text}")  # 添加日志
        return None
