from typing import List
import logging
import os
import time
from urllib.parse import urlparse
from io import BytesIO
from html import unescape
from PIL import Image
import requests
import cloudinary
import cloudinary.uploader
from cloudinary.utils import cloudinary_url
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()


# Cloudinary配置
cloudinary.config(
    cloud_name="dumwcxeui",
    api_key="712717216572355",
    api_secret="-sqH9W4PuUIii2L1yctPCqFitKU",
    secure=True
)

LOGGER = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")


def normalize_media_url(url: str) -> str:
    """清理 HTML 转义后的媒体 URL。"""
    return unescape(str(url)).strip().replace("&amp;", "&").replace("?amp;", "?").replace("&amp%3B", "&")


def compress_image(image_content: bytes, max_size: int = 800) -> bytes:
    """压缩图片，保持质量的同时减小文件大小

    Args:
        image_content: 原始图片内容
        max_size: 最大边长（宽或高）

    Returns:
        压缩后的图片内容
    """
    try:
        # 从二进制数据创建图片对象
        img = Image.open(BytesIO(image_content))

        # 保持原始格式
        format = img.format

        # 计算新的尺寸，保持宽高比
        ratio = min(max_size / img.width, max_size / img.height)
        if ratio < 1:  # 只有当图片大于目标尺寸时才调整
            new_size = (int(img.width * ratio), int(img.height * ratio))
            img = img.resize(new_size, Image.Resampling.LANCZOS)

        # 保存压缩后的图片到内存
        output = BytesIO()

        # 根据格式选择保存参数
        save_params = {}
        if format == "JPEG":
            save_params = {"format": "JPEG", "quality": 85, "optimize": True}
        elif format == "PNG":
            save_params = {"format": "PNG", "optimize": True}
        else:
            save_params = {"format": format or "JPEG"}

        img.save(output, **save_params)

        return output.getvalue()

    except Exception as e:
        LOGGER.error(f"Image compression failed: {e}")
        return image_content  # 如果压缩失败，返回原始内容


def upload_to_cloudinary(image_url: str, folder_name: str = "notion_recipes", max_retries: int = 3) -> str:
    """将图片上传到Cloudinary
    
    Args:
        image_url: 原始图片URL
        folder_name: Cloudinary文件夹名称
        max_retries: 最大重试次数
        
    Returns:
        Cloudinary的图片URL，失败时返回原始URL
    """
    for attempt in range(max_retries):
        try:
            # 确保URL是字符串类型
            url_str = str(image_url)
            
            # 先尝试直接上传URL
            try:
                LOGGER.info(f"Attempting direct URL upload to Cloudinary: {url_str}")
                upload_result = cloudinary.uploader.upload(
                    url_str,
                    folder=folder_name,
                    transformation={
                        'quality': 'auto',
                        'fetch_format': 'auto'
                    }
                )
                LOGGER.info(f"Image uploaded to Cloudinary successfully: {upload_result['secure_url']}")
                return upload_result['secure_url']
            except Exception as direct_error:
                LOGGER.warning(f"Direct URL upload failed: {direct_error}. Trying to download and upload...")
                
                # 如果直接上传失败，尝试先下载图片再上传
                response = requests.get(url_str, timeout=30)
                response.raise_for_status()
                
                # 压缩图片
                compressed_content = compress_image(response.content)
                
                # 上传到Cloudinary
                upload_result = cloudinary.uploader.upload(
                    BytesIO(compressed_content),
                    folder=folder_name,
                    transformation={
                        'quality': 'auto',
                        'fetch_format': 'auto'
                    }
                )
                
                LOGGER.info(f"Image downloaded and uploaded to Cloudinary successfully: {upload_result['secure_url']}")
                return upload_result['secure_url']
            
        except Exception as e:
            LOGGER.error(f"Attempt {attempt + 1} failed: {e}")
            if attempt == max_retries - 1:
                LOGGER.error(f"Failed to upload image to Cloudinary after {max_retries} attempts: {image_url}")
                return str(image_url)  # 返回原始URL作为fallback
            time.sleep(2**attempt)  # 指数退避
    
    return str(image_url)


def process_image_urls(image_urls: List[str], folder_name: str = "notion_recipes") -> List[str]:
    """处理多个图片 URL，上传到Cloudinary
    
    Args:
        image_urls: 图片URL列表
        folder_name: Cloudinary文件夹名称
        
    Returns:
        上传后的Cloudinary URL列表
    """
    uploaded_urls = []
    for url in image_urls:
        cloudinary_url = upload_to_cloudinary(url, folder_name)
        uploaded_urls.append(cloudinary_url)
        LOGGER.info(f"Image processed. Cloudinary URL: {cloudinary_url}")
    return uploaded_urls


def upload_video_to_cloudinary(video_url: str, folder_name: str = "notion_recipes/videos", max_retries: int = 2) -> str:
    """将视频上传到 Cloudinary，失败时返回原始 URL。"""
    for attempt in range(max_retries):
        try:
            url_str = normalize_media_url(video_url)
            LOGGER.info(f"Attempting video URL upload to Cloudinary: {url_str}")
            upload_result = cloudinary.uploader.upload(
                url_str,
                folder=folder_name,
                resource_type="video",
            )
            LOGGER.info(f"Video uploaded to Cloudinary successfully: {upload_result['secure_url']}")
            return upload_result["secure_url"]
        except Exception as e:
            LOGGER.error(f"Video upload attempt {attempt + 1} failed: {e}")
            if attempt == max_retries - 1:
                LOGGER.error(f"Failed to upload video to Cloudinary after {max_retries} attempts: {video_url}")
                return str(video_url)
            time.sleep(2**attempt)

    return str(video_url)


def process_video_url(video_url: str, folder_name: str = "notion_recipes/videos") -> str:
    """处理视频 URL，上传到 Cloudinary。"""
    return upload_video_to_cloudinary(video_url, folder_name)
