import os
import sys
from enum import Enum

ROOT_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__)))
LOG_DIR = os.path.join(ROOT_PATH, "logs")
XML_DIR = os.path.join(ROOT_PATH, "xmls")
SETTING_DIR = os.path.join(ROOT_PATH, "settings")

if os.path.join(ROOT_PATH, "core") not in sys.path:
    sys.path.append(os.path.join(ROOT_PATH, "core"))

class StatusCode(Enum):
    # 错误定义
    SUCCESS = (0, "请求成功")
    MISSING_IMAGE = (1, "未提供图像")
    INVALID_IMAGE = (2, "图像格式无效")
    MODEL_LOADING_ERROR = (3, "加载模型失败")
    MODEL_PREDICTION_ERROR = (4, "模型预测失败")
    INVALID_FILE = (5, "文件格式无效")
    INTERNAL_SERVICE_ERROR = (6, "内部接口调用失败")
    CONTENT_NOT_RECOGNIZED = (7, "未识别出内容")
    TEMPLATE_MATCHING_FAILED = (8, "模版匹配失败")
    LAYOUT_PARSING_FAILED = (9, "解析布局失败")
    INVALID_HEADER_FORMAT = (10, "非法的请求头格式")
    UNKNOWN_ERROR = (9999, "未知错误")

    def __init__(self, code, msg):
        self._value_ = code
        self.msg = msg

    @staticmethod
    def get(code):
        """根据错误码获取相应的错误信息"""
        # 使用 Enum 的方式查找
        for status in StatusCode:
            if status.value == code:
                return {"code": status.value, "msg": status.msg}
        return {"code": StatusCode.UNKNOWN_ERROR.value, "msg": StatusCode.UNKNOWN_ERROR.msg}


class CustomMatchingError(Exception):
    def __init__(self, status_code: StatusCode, extra_msg=""):
        self.code = status_code.value
        self.message = f"{status_code.msg}: {extra_msg}" if extra_msg else status_code.msg
        super().__init__(self.message)
