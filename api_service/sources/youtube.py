import re
import logging
from typing import Optional, Dict, Any
import os
import requests

from ..config import ROOT_DIR
from .base import ContentSource

LOGGER = logging.getLogger(__name__)

YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY")


class YouTubeSource(ContentSource):
    def get_source_name(self) -> str:
        return "YouTube"

    def extract_url(self, text: str) -> Optional[str]:
        # 直接返回URL，因为用户提供的就是完整URL
        return text

    def extract_content(self, url: str) -> Optional[Dict[str, Any]]:
        try:
            LOGGER.info(f"Processing YouTube URL: {url}")

            # 提取视频ID
            video_id = self._extract_video_id(url)
            if not video_id:
                return None

            # 获取视频信息
            video_info = self._get_video_info(video_id)
            # LOGGER.info(f"Video info: X{video_info}")
            if not video_info:
                return None

            # 返回处理后的内容
            return {
                "type": "视频",
                "title": video_info["title"],
                "images": [],  # YouTube视频缩略图可以后续添加
                "description": video_info["description"],
            }

        except Exception as e:
            LOGGER.error(f"Error in extract_youtube_content: {str(e)}")
            return None

    def _extract_video_id(self, url: str) -> Optional[str]:
        """从YouTube URL中提取视频ID"""
        try:
            patterns = [
                r"(?:v=|/)([a-zA-Z0-9_-]{11})(?:\?|&|$)",  # 标准和分享链接
                r"youtu\.be/([a-zA-Z0-9_-]{11})",  # 短链接
            ]

            for pattern in patterns:
                match = re.search(pattern, url)
                if match:
                    return match.group(1)

            return None
        except Exception as e:
            LOGGER.error(f"Error extracting video ID: {str(e)}")
            return None

    def _get_video_info(self, video_id: str) -> Optional[dict]:
        """使用YouTube API获取视频信息"""
        try:
            api_key = os.getenv("YOUTUBE_API_KEY")
            if not api_key:
                LOGGER.error("YouTube API key not found")
                return None

            url = "https://youtube.googleapis.com/youtube/v3/videos"
            params = {"part": "snippet", "id": video_id, "key": api_key}

            response = requests.get(url, params=params)
            response.raise_for_status()

            data = response.json()
            if not data.get("items"):
                return None

            video = data["items"][0]["snippet"]
            return {
                "title": video["title"],
                "description": video["description"],
                "channel": video["channelTitle"],
                "published_at": video["publishedAt"],
            }
        except Exception as e:
            LOGGER.error(f"YouTube API error: {str(e)}")
            return None
