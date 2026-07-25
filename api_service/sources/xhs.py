import re
import json
from typing import Dict, Any, Optional
import logging
import requests
from html import unescape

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
            return self._clean_shared_url(match.group(1))

        # 处理 xhslink.com 短链接
        xhslink_pattern = r"((?:https?://)?(?:www\.)?xhslink\.(?:com|cn)/[^\s，。]+)"
        match = re.search(xhslink_pattern, pasted_text, re.IGNORECASE)
        if match:
            short_url = self._clean_shared_url(match.group(1))
            if not short_url.startswith(("http://", "https://")):
                short_url = "https://" + short_url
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

        return self._clean_shared_url(match.group(1)) if match else None

    def _clean_shared_url(self, url: str) -> str:
        return url.strip().rstrip("。.,，)")

    def get_final_url(self, short_url: str) -> Optional[str]:
        try:
            response = requests.get(short_url, allow_redirects=True)
            response.raise_for_status()
            return response.url
        except requests.RequestException as e:
            LOGGER.error(f"An error occurred: {e}")
            return None

    def _get_meta_content(self, soup: BeautifulSoup, key: str) -> Optional[str]:
        meta = soup.find("meta", attrs={"property": key}) or soup.find("meta", attrs={"name": key})
        if meta and meta.get("content"):
            return meta["content"].strip()
        return None

    def _normalize_url(self, url: Optional[str]) -> Optional[str]:
        if not url:
            return None
        normalized_url = unescape(str(url)).strip()
        if "\\u" in normalized_url:
            try:
                normalized_url = json.loads(f'"{normalized_url}"')
            except json.JSONDecodeError:
                pass
        return (
            normalized_url.replace("\\/", "/")
            .replace("\\u002F", "/")
            .replace("\\u002f", "/")
            .replace("&amp;", "&")
            .replace("?amp;", "?")
            .replace("&amp%3B", "&")
        )

    def _dedupe_urls(self, urls: list[Optional[str]]) -> list[str]:
        deduped_urls = []
        for url in urls:
            normalized_url = self._normalize_url(url)
            if normalized_url and normalized_url.startswith("http") and normalized_url not in deduped_urls:
                deduped_urls.append(normalized_url)
        return deduped_urls

    def _is_valid_image_url(self, url: str) -> bool:
        image_hosts = ["xhscdn.com", "sns-webpic", "sns-img"]
        image_markers = [".jpg", ".jpeg", ".png", ".webp", "!nd_", "imageView2"]
        return any(host in url for host in image_hosts) and any(marker in url for marker in image_markers)

    def _find_json_values(self, data: Any, key: str) -> list[Any]:
        values = []
        if isinstance(data, dict):
            for item_key, item_value in data.items():
                if item_key == key:
                    values.append(item_value)
                values.extend(self._find_json_values(item_value, key))
        elif isinstance(data, list):
            for item in data:
                values.extend(self._find_json_values(item, key))
        return values

    def _extract_json_ld_video(self, soup: BeautifulSoup) -> Dict[str, Any]:
        for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
            raw_json = script.string or script.get_text()
            if not raw_json:
                continue

            try:
                data = json.loads(raw_json)
            except json.JSONDecodeError:
                continue

            candidates = data if isinstance(data, list) else [data]
            for candidate in candidates:
                if not isinstance(candidate, dict):
                    continue
                if candidate.get("@type") != "VideoObject" and not candidate.get("contentUrl"):
                    continue

                return {
                    "title": candidate.get("name"),
                    "description": candidate.get("description"),
                    "image_urls": self._dedupe_urls([candidate.get("thumbnailUrl")]),
                    "video_url": self._normalize_url(candidate.get("contentUrl")),
                    "duration": candidate.get("duration"),
                }

        return {}

    def _extract_video_backup_urls(self, soup: BeautifulSoup) -> list[str]:
        backup_urls = []
        for script in soup.find_all("script"):
            script_text = script.string or script.get_text()
            if not script_text or "backupUrls" not in script_text:
                continue

            for raw_url in re.findall(r'"backupUrls"\s*:\s*\[(.*?)\]', script_text):
                backup_urls.extend(re.findall(r'"([^"]+)"', raw_url))

        return self._dedupe_urls(backup_urls)

    def _extract_detail_title(self, soup: BeautifulSoup) -> Optional[str]:
        title_el = soup.select_one("#detail-title")
        if title_el:
            title = title_el.get_text(" ", strip=True)
            if title:
                return title
        return None

    def _extract_detail_description(self, soup: BeautifulSoup) -> Optional[str]:
        desc_el = soup.select_one("#detail-desc .note-text") or soup.select_one("#detail-desc")
        if desc_el:
            desc_copy = BeautifulSoup(str(desc_el), "html.parser")
            for tag in desc_copy.select(".tag, #hash-tag"):
                tag.decompose()
            description = desc_copy.get_text(" ", strip=True)
            if description:
                return description
        return None

    def _extract_dom_image_urls(self, soup: BeautifulSoup) -> list[str]:
        dom_image_urls = []
        selectors = [
            ".note-slider-img img",
            ".swiper-slide img",
            "#noteContainer img",
            "img[src*='xhscdn.com']",
        ]

        for selector in selectors:
            for img in soup.select(selector):
                img_url = self._normalize_url(img.get("src") or img.get("data-src"))
                if img_url and img_url.startswith("http") and img_url not in dom_image_urls:
                    dom_image_urls.append(img_url)

        return dom_image_urls

    def _extract_image_urls(self, soup: BeautifulSoup, json_ld_video: Dict[str, Any]) -> list[str]:
        image_tags = soup.find_all("meta", attrs={"property": "og:image"}) + soup.find_all(
            "meta", attrs={"name": "og:image"}
        )
        meta_image_urls = [tag.get("content") for tag in image_tags]
        json_ld_image_urls = json_ld_video.get("image_urls") or []
        dom_image_urls = self._extract_dom_image_urls(soup)

        return [
            image_url
            for image_url in self._dedupe_urls(meta_image_urls + json_ld_image_urls + dom_image_urls)
            if self._is_valid_image_url(image_url)
        ]

    def extract_content(self, url: str) -> Dict[str, Any]:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
            "Referer": "https://www.xiaohongshu.com/",
        }
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, "html.parser")

        json_ld_video = self._extract_json_ld_video(soup)
        video_backup_urls = self._extract_video_backup_urls(soup)

        # 判断内容类型
        video_url = (
            json_ld_video.get("video_url")
            or self._normalize_url(self._get_meta_content(soup, "og:video"))
            or (video_backup_urls[0] if video_backup_urls else None)
        )
        is_video = bool(video_url or soup.find("div", class_=["player-el"]))
        LOGGER.info(f"Is video: {is_video}")
        image_urls = self._extract_image_urls(soup, json_ld_video)

        title = self._get_meta_content(soup, "og:title") or json_ld_video.get("title") or self._extract_detail_title(soup)
        if not title and soup.title and soup.title.string:
            title = soup.title.string.strip()
        title = (title or "小红书笔记").replace(" - 小红书", "")

        description = (
            self._get_meta_content(soup, "og:description")
            or json_ld_video.get("description")
            or self._get_meta_content(soup, "description")
            or self._extract_detail_description(soup)
            or ""
        )

        # return title, image_urls, description
        return {
            "type": "视频" if is_video else "图文",
            "title": title,
            "images": image_urls,
            "description": description,
            "video_url": video_url,
            "video_backup_urls": video_backup_urls,
        }
