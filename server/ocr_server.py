
import json

import requests
from config import CustomMatchingError, StatusCode
from logger_setup import logger


import os
import sys
import yaml


def get_config_path():
    """
    智能获取配置文件路径，优先尝试上一级目录，失败则尝试当前目录
    """
    # 确定基础目录
    base_dir = os.path.dirname(sys.executable if getattr(sys, 'frozen', False)
                               else os.path.abspath(__file__))

    # 尝试的路径列表：优先上一级目录，然后当前目录
    candidate_paths = [
        os.path.join(os.path.dirname(base_dir), 'app_config.yaml'),  # 上一级目录
        os.path.join(base_dir, 'app_config.yaml')  # 当前目录
    ]

    # 返回第一个存在的配置文件路径
    for path in candidate_paths:
        if os.path.isfile(path):
            return path

    # 没有找到配置文件
    raise FileNotFoundError("找不到配置文件: app_config.yaml")


# 加载配置
try:
    config_path = get_config_path()
    with open(config_path, 'r', encoding='utf-8') as f:
        app_config = yaml.safe_load(f)
except FileNotFoundError as e:
    print(f"错误: {e}")
    sys.exit(1)
except yaml.YAMLError as e:
    print(f"配置文件解析错误: {e}")
    sys.exit(1)


def do_ocr(file, file_path):
    """调用OCR服务进行图像文本识别处理"""
    ocr_service_url = f"http://{app_config['service']['ocr_service_host']}:{app_config['service']['ocr_service_port']}/gdie/ocr/"
    try:
        # 准备multipart/form-data数据
        files = {
            'file': (file.filename, file, 'application/octet-stream')
        }
        data = {
            'file_path': file_path
        }
        # 执行OCR服务调用
        http_response = requests.post(
            url=ocr_service_url,
            files=files,
            data=data,
            timeout=app_config['service']['timeout']
        )

        # 响应有效性验证
        http_response.raise_for_status()
        ocr_response = http_response.json()

        # 业务状态校验
        if ocr_response.get("code") != 200:
            service_error = ocr_response.get("message", "OCR服务返回未知错误")
            raise RuntimeError(f"OCR服务异常: {service_error}")
        return ocr_response.get("data", "")

    except requests.exceptions.RequestException as req_err:
        error_context = f"OCR服务通信异常: {str(req_err)}"
        raise CustomMatchingError(StatusCode.INTERNAL_SERVICE_ERROR, error_context)
    except json.JSONDecodeError as json_err:
        error_context = f"OCR响应解析失败: {str(json_err)}"
        raise CustomMatchingError(StatusCode.INTERNAL_SERVICE_ERROR, error_context)
    except Exception as generic_err:
        error_context = f"OCR处理异常: {str(generic_err)}"
        raise CustomMatchingError(StatusCode.INTERNAL_SERVICE_ERROR, error_context)