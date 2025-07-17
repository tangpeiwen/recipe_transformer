import requests
from typing import Dict, Any, Optional, List
import logging

from bs4 import BeautifulSoup

from .base import ContentSource

LOGGER = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")


class DoubanSource(ContentSource):
    def get_source_name(self) -> str:
        return "豆瓣"

    def extract_url(self, text: str) -> Optional[str]:
        return text

    def extract_content(self, url: str) -> Dict[str, Any]:
        """
        提取豆瓣文章内容

        Args:
            url: 微信文章URL

        Returns:
            Tuple[str, List[str], str]: (标题, 图片URL列表, 描述)
        """
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                "Connection": "keep-alive",
                "Cookie": "bid=eCyS54Ud1nk",  # valid cookie
                "Referer": "https://www.douban.com/",
                "Sec-Fetch-Dest": "document",
                "Sec-Fetch-Mode": "navigate",
                "Sec-Fetch-Site": "same-origin",
                "Sec-Fetch-User": "?1",
                "Upgrade-Insecure-Requests": "1",
            }

            response = requests.get(url, headers=headers)

            soup = BeautifulSoup(response.text, "html.parser")

            title = self._extract_title(soup)
            description = self._extract_description(soup)
            images = self._extract_images(soup)

            # return title, images, description
            return {"type": "图文", "title": title, "images": images, "description": description}
        except Exception as e:
            raise Exception(f"Failed to extract WeChat content: {e}")

    def _extract_title(self, soup) -> str:
        title = soup.find("h1")
        if title:
            extracted_title = title.get_text(strip=True)
            return extracted_title
        LOGGER.warning("No title found, returning default")  # 添加日志
        return None

    def _extract_description(self, soup) -> str:
        # content_div = soup.find("div", id="js_content")
        note_div = soup.find("div", class_=lambda x: x and "note" in x)
        if note_div:
            seen_texts = set()
            formatted_text = []

            paragraphs = note_div.find_all("p")
            for p in paragraphs:
                text = p.get_text(strip=True)
                if text and text not in seen_texts:
                    formatted_text.append(text)
                    seen_texts.add(text)
            content = "\n".join(formatted_text)
            return content
        return None

    def _extract_images(self, soup) -> List[str]:
        images = []
        for img in soup.find_all("img"):
            src = img.get("src")
            if src and "doubanio.com/view/note" in src:
                images.append(src)
        return images
