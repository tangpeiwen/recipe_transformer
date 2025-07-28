import re
from typing import Dict, Any, Optional
import logging
import requests

from bs4 import BeautifulSoup

from .base import ContentSource

LOGGER = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")


class XiaohongshuSource(ContentSource):
    def get_source_name(self) -> str:
        return "小红书"

    def extract_url(self, pasted_text: str) -> Optional[str]:
        # 专门处理小红书链接的正则表达式
        xhs_pattern = r"(https?://(?:www\.)?xiaohongshu\.com/discovery/item/[a-zA-Z0-9]+(?:\?[^，\s]+)?)"
        match = re.search(xhs_pattern, pasted_text)

        if match:
            return match.group(1)

        # 处理 xhslink.com 短链接
        xhslink_pattern = r"(xhslink\.com/[^\s，]+)"
        match = re.search(xhslink_pattern, pasted_text)
        if match:
            short_url = "https://" + match.group(1)
            LOGGER.info(f"Found xhslink short URL: {short_url}")
            # 获取重定向后的最终URL
            final_url = self.get_final_url(short_url)
            if final_url:
                LOGGER.info(f"Resolved to final URL: {final_url}")
                return final_url
            else:
                LOGGER.warning(f"Failed to resolve short URL: {short_url}")
                return short_url

        # 如果不是小红书链接，使用通用模式
        url_pattern = r"(https?://[^，\s]+)"
        match = re.search(url_pattern, pasted_text)

        return match.group(1) if match else None

    def get_final_url(self, short_url: str) -> Optional[str]:
        try:
            response = requests.get(short_url, allow_redirects=True)
            response.raise_for_status()
            return response.url
        except requests.RequestException as e:
            LOGGER.error(f"An error occurred: {e}")
            return None

    def extract_content(self, url: str) -> Dict[str, Any]:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        response = requests.get(url)
        soup = BeautifulSoup(response.content, "html.parser")

        # 判断内容类型
        is_video = bool(soup.find("div", class_=["player-el"]))
        LOGGER.info(f"Is video: {is_video}")
        image_tags = soup.find_all("meta", attrs={"name": "og:image"})
        image_urls = [tag["content"] for tag in image_tags if "content" in tag.attrs]

        title_tag = soup.find("meta", attrs={"name": "og:title"})
        title = title_tag["content"] if title_tag and "content" in title_tag.attrs else None
        title = title.replace(" - 小红书", "")

        description_tag = soup.find("meta", attrs={"name": "description"})
        description = description_tag["content"] if description_tag and "content" in description_tag.attrs else None

        # return title, image_urls, description
        return {"type": "视频" if is_video else "图文", "title": title, "images": image_urls, "description": description}
