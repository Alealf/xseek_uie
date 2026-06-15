import os
import re
import json
from typing import Dict, List, Any, Generator, Set
from pydantic import BaseModel
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_core.output_parsers import JsonOutputParser


# =========
# 配置区
# =========

def get_config_path():
    import sys
    if getattr(sys, 'frozen', False):  # 判断是否打包
        base_path = os.path.dirname(sys.executable)
    else:
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, '../app_config.yaml')


# 读取配置
config_path = get_config_path()
import yaml

with open(config_path, 'r', encoding='utf-8') as f:
    app_config = yaml.safe_load(f)

class Config:
    """配置类，集中管理所有配置参数"""
    OPENAI_API_KEY = app_config['qwen_config']['OPENAI_API_KEY']
    OPENAI_API_BASE = app_config['qwen_config']['OPENAI_API_BASE']
    MODEL_NAME = app_config['qwen_config']['MODEL_NAME']
    TEMPERATURE = 0


# 初始化LLM
def init_llm() -> ChatOpenAI:
    """初始化语言模型"""
    return ChatOpenAI(
        base_url=Config.OPENAI_API_BASE,
        api_key=Config.OPENAI_API_KEY,
        model=Config.MODEL_NAME,
        temperature=Config.TEMPERATURE,
        extra_body={"chat_template_kwargs": {"enable_thinking": False}},
        streaming=True  # 流式开关已开启，核心依赖此参数
    )


llm = init_llm()


# =========
# 数据模型定义
# =========
class ExtractResult(BaseModel):
    """提取结果模型"""
    data: Dict[str, Any]
    confidence: Dict[str, Any]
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
- Inside "data" you put each key (company_name, …) directly.
- Do NOT wrap "data" inside another "data" object.
- If a value spans multiple OCR lines, return ALL indices in reading order.
- If the value contains multiple OCR items, all indexes are returned in the reading order.
- Do NOT return label lines (e.g., '开票单位', '发票号') as indices; return the line(s) that contain the VALUE.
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
    """LLM调用工具类，包含流式和非流式处理方法"""

    def __init__(self, llm: ChatOpenAI):
        self.llm = llm
        self.parser = JsonOutputParser()
        self.field_pattern = re.compile(
            r'"([^"]+?)":\s*{\s*'  # 匹配字段名："key": {
            r'"value":\s*"([^"]*?)"\s*,\s*'  # 匹配value: "xxx",
            r'"ocr_indices":\s*\[\s*([\d,\s]*?)\s*\]\s*,\s*'  # 匹配ocr_indices: [1,2,...],
            r'"confidence":\s*(\d+\.\d+)\s*'  # 匹配confidence: 0.xx
            r'}\s*[,}]'  # 匹配闭合 } 后面跟逗号或大括号
        )

    def extract(self, keys: List[str], describes: List[str], text: str) -> Dict[str, Any]:
        """调用LLM进行信息抽取（非流式）"""
        messages = [
            SystemMessage(content=PromptBuilder.make_system_prompt(keys, describes)),
            HumanMessage(content=PromptBuilder.make_user_prompt(text)),
        ]

        # 流式获取分块并拼接内容
        raw_output = ""
        print("\n[流式输出开始] >>> ")
        for chunk in self.llm.stream(messages):  # 使用类内LLM实例
            chunk_content = chunk.content
            raw_output += chunk_content  # 累加分块内容
            print(chunk_content, end="", flush=True)  # 实时打印（CLI 流式效果）
        print("\n<<< [流式输出结束]\n")

        # 拼接完成后解析 JSON
        try:
            # 最后一次返回解析后的结构化数据（调整格式）
            parsed_result = self._parse_output(raw_output)
            # 确保返回格式符合要求
            formatted_result = self._ensure_format(parsed_result, keys)
            return formatted_result
        except Exception:
            raise ValueError("Invalid JSON output from LLM")


    def extract_stream(self, keys: List[str], describes: List[str], text: str) -> Generator[Any, None, None]:
        """调用LLM进行信息抽取（流式处理）"""
        try:
            messages = [
                SystemMessage(content=PromptBuilder.make_system_prompt(keys, describes)),
                HumanMessage(content=PromptBuilder.make_user_prompt(text)),
            ]

            print("\n[流式输出开始] >>> ")
            raw_output = ""
            returned_fields: Set[str] = set()  # 记录已返回的字段，避免重复
            for chunk in self.llm.stream(messages):  # 使用类内LLM实例
                chunk_content = chunk.content
                raw_output += chunk_content
                print(chunk_content, end="", flush=True)  # 实时打印
                # 中间返回原始积累的字符串
                # 校验当前积累的内容中是否有完整字段
                matches = self.field_pattern.findall(raw_output)
                for match in matches:
                    field_name = match[0]
                    if field_name not in returned_fields:
                        # 构建完整字段结构
                        field_data = {
                            "value": match[1],
                            "ocr_indices": [int(idx.strip()) for idx in match[2].split(',') if idx.strip()],
                            "confidence": float(match[3])
                        }
                        # 返回单个字段的结果（包含字段名和内容）
                        yield {
                            "status": "partial",
                            "field": field_name,
                            "data": field_data
                        }
                        returned_fields.add(field_name)

            # 最后一次返回解析后的结构化数据（调整格式）
            parsed_result = self._parse_output(raw_output)
            formatted_result = self._ensure_format(parsed_result, keys)
            yield {
                "status": "complete",
                "data": formatted_result
            }

            print("\n<<< [流式输出结束]\n")

        except Exception as e:
            # 异常时返回标准错误结构
            yield {
                "status": "error",
                "data": {k: {"value": None, "ocr_indices": [], "confidence": 0.0} for k in keys},
                "missing": keys.copy(),
                "error": f"Extraction failed: {str(e)}"
            }

    def _parse_output(self, raw_output: str) -> Dict[str, Any]:
        """解析LLM输出"""
        try:
            return json.loads(raw_output)
        except json.JSONDecodeError:
            return self.parser.parse(raw_output)

    def _ensure_format(self, result: Dict[str, Any], keys: List[str]) -> Dict[str, Any]:
        """确保输出格式符合要求"""
        if not isinstance(result, dict):
            return {"data": {}, "missing": keys.copy()}

        # 确保包含必要的顶级字段
        if "data" not in result or not isinstance(result["data"], dict):
            result["data"] = {}
        if "missing" not in result or not isinstance(result["missing"], list):
            result["missing"] = []

        # 确保data中包含所有请求的key
        for key in keys:
            if key not in result["data"]:
                result["data"][key] = {
                    "value": None,
                    "ocr_indices": [],
                    "confidence": 0.0
                }

        return result


llm_extractor = LLMExtractor(llm)


# =========
# 主提取函数
# =========
def qwen_instruct_extract(keys: List[str], describes: List[str], text: str) -> Dict[str, Any]:
    """
    主提取函数：从文本中提取指定字段（非流式）
    Args:
        keys: 要提取的字段列表
        describes: 字段描述列表
        text: 输入文本
    Returns:
        提取结果字典
    """
    try:
        payload = llm_extractor.extract(keys, describes, text)
        return payload
    except Exception as e:
        return {
            "data": {k: {"value": None, "ocr_indices": [], "confidence": 0.0} for k in keys},
            "missing": keys.copy(),
            "error": f"Extraction failed: {str(e)}"
        }


def qwen_instruct_extract_stream(keys: List[str], describes: List[str], text: str) -> Generator[Any, None, None]:
    """
    流式版本的主提取函数
    """
    yield from llm_extractor.extract_stream(keys, describes, text)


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

    # 测试非流式提取
    print("===== 非流式提取结果 =====")
    result = qwen_instruct_extract(sample_keys, sample_describes, sample_text)
    print(json.dumps(result, ensure_ascii=False, indent=2))

    # 测试流式提取（按完整字段返回）
    print("\n===== 流式提取结果（按字段返回） =====")
    for chunk in qwen_instruct_extract_stream(sample_keys, sample_describes, sample_text):
        if chunk["status"] == "partial":
            print(f"【已完成字段】{chunk['field']}")
            print(f"内容: {json.dumps(chunk['data'], ensure_ascii=False, indent=2)}\n")
        elif chunk["status"] == "complete":
            print("【最终完整结果】")
            print(json.dumps(chunk['data'], ensure_ascii=False, indent=2))
        else:
            print("【错误信息】")
            print(json.dumps(chunk, ensure_ascii=False, indent=2))

