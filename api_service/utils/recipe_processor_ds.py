import json
import logging
from typing import Dict, Optional
from .claude_api import call_claude_api
from .deepseek_api import call_ds_api

LOGGER = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")


def process_recipe(content: str) -> Optional[Dict]:
    prompt = """
    请分析以下和做菜相关的内容。它可能是完整菜谱，也可能只是评论、补充技巧、调味比例、替代做法或个人笔记。请尽量结构化提取以下信息：
    1. 原料列表（主要食材，如肉类、蔬菜、主食等）
    2. 原料用量列表（如牛奶100克，牛肉1块等），如果原料没有用量，请不要记录
    3. 调味品列表（如盐、糖、酱油、醋、香料等）
    4. 调味品用量列表（如盐1勺，糖10g等），如果调味品没有用量，请不要记录
    5. 烹饪步骤列表（步骤尽可能详细完整，请记录原文提到的细节做法）
    6. 判断内容/菜谱的类型
    7. 如果原文中有提到和菜谱相关的tips、评论补充、替代做法、比例说明、避坑经验，或者应该着重注意的地方，请记得记录。
    8. 如果原文中对食材有特殊分组（如A部分、B部分等），请保留这些分组信息。

    Format your response as a JSON string with the following structure:
    {
        "ingredients": ["原料1", "原料2", ...],
        "ingredients_with_quantity": [{"name": "原料1", "quantity": "100克"}, {"name": "原料2", "quantity": "200克"}],
        "seasonings": ["调味品1", "调味品2", ...],
        "seasonings_with_quantity": [{"name": "调味品1", "quantity": "1勺"}, {"name": "调味品2", "quantity": "2勺"}],
        "steps": ["步骤1", "步骤2", ...],
        "type": "荤菜🍗" or "素菜🥦" or "甜点🍰" or "小食🧆" or "主食🍚" or "汤🥘" or "饮品🍹" or "面包🍞" or "点心🍡" or "Tips📝" or "笔记📝",
        "special_tips": ""
    }
    Ensure your response is a valid JSON string and nothing else.

    注意：
    - 如果某个类别没有相应的项目，请使用空列表 []。
    - 如果内容不是完整菜谱，而是评论、技巧、调味比例、变体或备忘，请将 type 设置为 "Tips📝" 或 "笔记📝"。
    - 对于评论/技巧类内容，仍然尽量提取其中出现的原料、调味品、用量和可执行步骤；无法形成步骤时，放入 special_tips。
    - 对于难以分类的项目，请根据其在烹饪中的主要用途进行最佳判断。
    - 请尽可能保留原文中的细节，无论是原料还是做菜步骤的详细描述。
    - 烹饪步骤请按照原文的顺序记录，并且尽可能详细完整。
    - 重要：提取步骤时请去掉所有数字标号（如1.、2.、1.1、1.2等），只保留步骤的具体内容，因为系统会自动添加数字编号。
    """

    response = call_ds_api(prompt, content)

    if response:
        try:
            return json.loads(response)
        except json.JSONDecodeError as e:
            LOGGER.error(f"Error decoding JSON: {e}")
            LOGGER.error("Response content:", response)

    LOGGER.error("Failed to get valid response from DeepSeek API")
    return None
