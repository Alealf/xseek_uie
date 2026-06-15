import os
import json
import torch
from typing import Dict, List, Any
from pydantic import BaseModel
from langchain_core.messages import SystemMessage, HumanMessage
from transformers import TextStreamer

from scripts.model_manager import ModelManager, model_manager, app_config
from logger_setup import logger


# =========
# 配置区
# =========
class Config:
    """配置类，集中管理所有配置参数"""
    # 从模型配置中获取第一个模型ID作为默认值
    MODEL_ID = None
    model_names = list(app_config['model_config'].keys()) if app_config.get('model_config') else []
    if model_names:
        MODEL_ID = app_config['model_config'][model_names[0]]['model_id']
    MAX_NEW_TOKENS = 2048
    TEMPERATURE = 0
    TOP_P = 0.8  # 新增top_p参数


# =========
# 数据模型定义
# =========
class ExtractResult(BaseModel):
    """提取结果模型"""
    data: Dict[str, Any]
    missing: List[str]


# =========
# 提示词构建器
# =========
class PromptBuilder:
    """提示词构建工具类"""

    @staticmethod
    def make_system_prompt(keys: List[str], describes: List[str]) -> str:
        """构建系统提示词"""
        # 创建key和描述的对应关系
        key_descriptions = "\n".join([f"- {key}: {desc}" for key, desc in zip(keys, describes)])

        return f"""You are an information extraction assistant.
You receive OCR items (index + text). Extract these keys: {keys}.
Return STRICT VALID JSON.

Key Descriptions:
{key_descriptions}

Schema (exactly):
{{
  "data": {{
    "<key>": {{
      "value": "<string or null>",
      "ocr_indices": [<int>...]   // one or more indices; empty or [null] if missing
      "confidence": <float 0~1>
    }}
  }},
  "missing": [<keys you couldn't find>]
}}

Rules:
- Every key appears only once.
- Do not repeat fields.
- No trailing commas.
- All objects must be properly closed.
- Never output explanatory text.
- The JSON must have exactly 2 top-level fields: "data",  "missing".
- Inside "data" you put each key directly.
- Do NOT wrap "data" inside another "data" object.
- If a value spans multiple OCR lines, return ALL indices in reading order.
- Do NOT return label lines as indices; return the line(s) that contain the VALUE.
- Output must be ONE single valid JSON object. 
- Do not repeat any top-level key.
- Ensure all braces/brackets are closed.
"""

    @staticmethod
    def make_user_prompt(text: str) -> str:
        """构建用户提示词"""
        return f"TEXT:\n{text}\n"


# =========
# LLM调用器
# =========
class LLMExtractor:
    """LLM调用工具类（使用本地加载的模型）"""

    def __init__(self, model_manager: ModelManager, model_id: str = None):
        self.model_manager = model_manager
        self.model_id = model_id or Config.MODEL_ID
        if not self.model_id:
            raise ValueError("未配置模型ID，请检查配置文件")

        # 从模型管理器获取资源
        self.tokenizer = self.model_manager.get_tokenizer(self.model_id)
        self.model = self.model_manager.get_model(self.model_id)
        self.generation_config = self.model_manager.get_generation_config(self.model_id)

        # 创建流式处理器
        self.streamer = TextStreamer(self.tokenizer, skip_prompt=True, skip_special_tokens=True)

        # 设置生成参数
        if self.generation_config:
            self.generation_config.temperature = Config.TEMPERATURE
            self.generation_config.top_p = Config.TOP_P
        else:
            self.generation_config = {
                "temperature": Config.TEMPERATURE,
                "top_p": Config.TOP_P
            }

    def prepare_input(self, messages: List) -> Dict[str, Any]:
        """准备模型输入（复用对话模板）"""
        text = self.tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True,
        )
        return self.tokenizer([text], return_tensors="pt").to(self.model.device)

    def extract(self, keys: List[str], describes: List[str], text: str) -> Dict[str, Any]:
        """调用本地LLM进行信息抽取（支持流式输出）"""
        messages = [
            SystemMessage(content=PromptBuilder.make_system_prompt(keys, describes)),
            HumanMessage(content=PromptBuilder.make_user_prompt(text)),
        ]

        # 准备模型输入
        model_inputs = self.prepare_input(messages)

        print("\n[流式输出开始] >>> ")

        # 执行流式生成
        with torch.no_grad():
            generated_ids = self.model.generate(
                **model_inputs,
                generation_config=self.generation_config,
                max_new_tokens=Config.MAX_NEW_TOKENS,
                streamer=self.streamer  # 使用原生流式处理器
            )

        print("\n<<< [流式输出结束]\n")

        # 解码完整输出
        raw_output = self.tokenizer.decode(generated_ids[0], skip_special_tokens=True)
        logger.info(f"模型输出: {raw_output[:500]}...")  # 限制日志长度

        # 解析输出结果
        try:
            return self._parse_output(raw_output)
        except Exception as e:
            raise ValueError(f"解析LLM输出失败: {str(e)}")

    def _parse_output(self, raw_output: str) -> Dict[str, Any]:
        """解析LLM输出（兼容代码块格式）"""
        # 提取代码块中的JSON
        if "```json" in raw_output:
            json_str = raw_output.split("```json")[1].split("```")[0].strip()
        elif "```" in raw_output:
            json_str = raw_output.split("```")[1].split("```")[0].strip()
        else:
            json_str = raw_output.strip()

        try:
            result = json.loads(json_str)
            # 验证顶级字段
            if not all(k in result for k in ["data", "missing"]):
                raise ValueError("JSON缺少'data'或'missing'字段")
            return result
        except json.JSONDecodeError as e:
            raise ValueError(f"JSON解析错误: {str(e)}") from e


# 初始化本地模型提取器
try:
    llm_extractor = LLMExtractor(model_manager)
except Exception as e:
    logger.error(f"初始化提取器失败: {str(e)}")
    llm_extractor = None


# =========
# 主提取函数
# =========
def transformer_infer_extract(keys: List[str], describes: List[str], text: str) -> Dict[str, Any]:
    """
    主提取函数：从文本中提取指定字段
    Args:
        keys: 要提取的字段列表
        describes: 字段描述列表
        text: 输入文本
    Returns:
        提取结果字典
    """
    if not llm_extractor:
        return {
            "data": {k: None for k in keys},
            "missing": keys.copy(),
            "error": "提取器初始化失败"
        }

    try:
        # 调用本地LLM进行提取
        payload = llm_extractor.extract(keys, describes, text)

        # 确保返回格式正确
        if not isinstance(payload, dict):
            payload = {}

        # 确保包含必要的顶级字段
        if "data" not in payload or not isinstance(payload["data"], dict):
            payload["data"] = {}
        if "missing" not in payload or not isinstance(payload["missing"], list):
            payload["missing"] = []

        return payload

    except Exception as e:
        # 发生异常时返回默认结构
        return {
            "data": {k: {"value": None, "ocr_indices": [], "confidence": 0.0} for k in keys},
            "missing": keys.copy(),
            "error": f"提取失败: {str(e)}"
        }


# =========
# 示例和测试
# =========
if __name__ == "__main__":
    sample_keys = ["开票单位", "发票号", "金额合计", "开票日期"]
    sample_describes = ["开票单位下的企业单位名称", "发票号码", "金额合计", "开票日期"]
    sample_text = """OCR items:
    0: 发票信息：
    1: 开票单位
    100: 上海界吉
    101: 信息技术有限公司
    3: 发票号
    4: No. 2024-0918-XYZ
    5: 金额合计
    6: ¥ 12,345.67
    7: 开票日期
    8: 2024/09/18
    9: 备注
    10: 增值税专用发票
    """

    result = transformer_infer_extract(sample_keys, sample_describes, sample_text)
    print(json.dumps(result, ensure_ascii=False, indent=2))
