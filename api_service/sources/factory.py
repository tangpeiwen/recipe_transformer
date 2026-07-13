from typing import Optional
import logging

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

        if "mp.weixin" in text:
            LOGGER.info("Creating WechatSource")  # 添加日志
            return WechatSource()
        elif "xiaohongshu.com" in text or "xhslink.com" in text:
            LOGGER.info("Creating XiaohongshuSource")  # 添加日志
            return XiaohongshuSource()
        elif "douban" in text:
            LOGGER.info("Creating DoubanSource")  # 添加日志
            return DoubanSource()
        elif "youtube.com" in text or "youtu.be" in text:
            LOGGER.info("Creating YouTubeSource")
            return YouTubeSource()
        elif "xiachufang.com" in text:
            LOGGER.info("Creating XiachufangSource")
            return XiachufangSource()
        elif text.strip():
            LOGGER.info("Creating PlainTextSource")
            return PlainTextSource()
        LOGGER.warning(f"No matching source found for text: {text}")  # 添加日志
        return None
