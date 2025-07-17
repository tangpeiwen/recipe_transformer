from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Tuple


class ContentSource(ABC):
    """内容来源的基类"""

    @abstractmethod
    def get_source_name(self) -> str:
        """获取来源名称，用于 Notion 的 Source 字段"""
        pass

    @abstractmethod
    def extract_url(self, text: str) -> Optional[str]:
        """从粘贴文本中提取URL"""
        pass

    @abstractmethod
    def extract_content(self, url: str) -> Tuple[str, List[str], str]:
        """
        提取内容，返回 (标题, 图片列表, 描述)

        Args:
            url: 文章URL

        Returns:
            Tuple[str, List[str], str]: (标题, 图片URL列表, 描述)
        """
        pass

    @abstractmethod
    def get_source_name(self) -> str:
        """获取来源名称"""
        pass
