import json
import mimetypes
import os
import re
import time
import uuid
from functools import wraps
from pathlib import Path
from urllib.parse import unquote

from flask import Flask, Blueprint, Response, request, stream_with_context

from config import CustomMatchingError, StatusCode
from logger_setup import logger
from scripts.main_process import main_process
from server.minio_server import upload_file_to_minio, minio_client, MINIO_BUCKET_NAME
from server.ocr_server import do_ocr

# 初始化Flask应用
app = Flask(__name__)
app.json.ensure_ascii = False  # 确保JSON响应中的中文字符正常显示


# 配置路径获取
def get_config_path():
    import sys
    if getattr(sys, 'frozen', False):  # 判断是否打包
        base_path = os.path.dirname(sys.executable)
    else:
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, 'app_config.yaml')


# 读取配置
config_path = get_config_path()
import yaml

with open(config_path, 'r', encoding='utf-8') as f:
    app_config = yaml.safe_load(f)

# 定义路由蓝图
routes = Blueprint('gdie', __name__)

# 创建临时目录
TEMP_DIR = Path('temp')
TEMP_DIR.mkdir(exist_ok=True)


def normalize_list(field, data):
    """
    统一处理传来的字段，确保返回列表类型

    Args:
        field: 字段
        data: 包含fields的字典

    Returns:
        dict: 处理后的数据字典
    """
    # 统一处理extraction_fields，确保返回列表类型
    if field in data:
        field_value = data[field]

        # 情况1: 已经是列表类型，直接使用
        if isinstance(field_value, list):
            data[field] = field_value

        # 情况2: 字符串类型，尝试解析
        elif isinstance(field_value, str):
            # 尝试解析JSON格式字符串（如"[\"field1\", \"field2\"]"）
            try:
                parsed = json.loads(field_value)
                if isinstance(parsed, list):
                    data[field] = parsed
                else:
                    # 如果解析结果不是列表，当作单个字段处理
                    data[field] = [parsed]
            except (json.JSONDecodeError, TypeError):
                # 解析失败，尝试逗号分隔格式（如"field1,field2"）
                field_value = field_value.replace('，', ',')
                if ',' in field_value:
                    data[field] = [f.strip() for f in field_value.split(',') if f.strip()]
                # 尝试正则提取引号中的内容（兼容原代码逻辑）
                elif re.search(r'"[^"]*"', field_value):
                    data[field] = re.findall(r'"([^"]*)"', field_value)
                # 当作单个字段处理
                else:
                    data[field] = [field_value.strip()] if field_value.strip() else []

        # 情况3: 其他类型，转换为列表
        else:
            data[field] = [field_value]

    # 确保extraction_fields始终存在且为列表
    if field not in data:
        data[field] = []

    return data


def get_request_data():
    """获取请求数据的方法，支持JSON和表单格式，优化extraction_fields处理"""
    mime_type = request.mimetype
    data = {}

    if mime_type == 'application/json':
        # 处理JSON数据
        data = request.get_json() or {}
    elif mime_type == 'multipart/form-data':
        # 处理表单数据，支持多值字段
        form_data = {}
        for key in request.form:
            values = request.form.getlist(key)
            # 单值字段取第一个值，多值字段保留列表
            form_data[key] = values[0] if len(values) == 1 else values
        data = form_data
    else:
        raise CustomMatchingError(StatusCode.INVALID_HEADER_FORMAT, mime_type)

    # 统一处理extraction_fields，确保返回列表类型
    data = normalize_list('extraction_fields', data)
    data = normalize_list('extract_fields_description', data)

    return data


def handle_request_errors(func):
    """统一处理请求错误的装饰器，确保所有异常被捕获"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        # 生成或获取请求ID，用于日志追踪
        request_id = str(uuid.uuid4()).split('-')[0]
        try:
            # 执行被装饰的路由函数
            return func(*args, **kwargs)
        except CustomMatchingError as error:
            # 处理已知业务错误（自定义异常）
            logger.error(f"[{request_id}] 业务错误: {error.message}")
            response = {
                "code": error.code,
                "message": error.message,
                "status": "failed",
                "requestId": request_id
            }
        except Exception as error:
            # 处理所有未预期的异常（通用异常）
            logger.exception(f"[{request_id}] 系统错误: {str(error)}")
            response = {
                "code": StatusCode.UNKNOWN_ERROR.value,
                "message": f"服务器内部错误: {str(error)}",  # 包含具体错误信息便于调试
                "status": "failed",
                "requestId": request_id
            }
        # 统一返回JSON响应
        return Response(
            json.dumps(response, ensure_ascii=False),
            mimetype='application/json',
            status=500 if isinstance(error, Exception) else 400  # 区分服务器错误和客户端错误
        )
    return wrapper


def validate_uploaded_file(uploaded_file):
    """验证上传的文件"""
    # 安全检查文件名
    filename = unquote(uploaded_file.filename, encoding='utf-8')
    file_ext = os.path.splitext(filename)[1].lower().lstrip('.')

    # 检查文件扩展名
    if file_ext not in app_config['file']['supported_extensions']:
        raise CustomMatchingError(
            StatusCode.INVALID_FILE,
            f"不支持的文件格式 [{file_ext}]，请使用 {app_config['file']['supported_extensions']}"
        )

    # 检查MIME类型
    file_mimetype, _ = mimetypes.guess_type(filename)
    if file_mimetype not in app_config['file']['supported_mimetypes']:
        raise CustomMatchingError(
            StatusCode.INVALID_FILE,
            f"不支持的文件类型 [{file_mimetype}]"
        )

    # 检查文件大小
    uploaded_file.seek(0, os.SEEK_END)
    file_size = uploaded_file.tell()
    uploaded_file.seek(0)  # 重置文件指针

    max_file_size = int(app_config['file']['max_file_size'])
    if file_size > max_file_size:
        raise CustomMatchingError(
            StatusCode.INVALID_FILE,
            f"文件大小超过限制 ({file_size} > {max_file_size})"
        )

    return filename, file_ext, file_size


def upload_to_minio(uploaded_file, request_id, file_ext):
    """上传文件到MinIO"""
    try:
        # 保存临时文件
        local_path = TEMP_DIR / f"{request_id}.{file_ext}"
        with open(local_path, 'wb') as f:
            f.write(uploaded_file.read())

        # 构建MinIO存储路径
        minio_path = f"{request_id}/input_{request_id}.{file_ext}"
        success = upload_file_to_minio(
            minio_client,
            MINIO_BUCKET_NAME,
            minio_path,
            str(local_path)
        )

        if not success:
            raise CustomMatchingError(
                StatusCode.LAYOUT_PARSING_FAILED,
                "文件上传失败"
            )

        logger.info(f"[{request_id}] 文件上传成功: {minio_path}")
        return local_path

    except Exception as upload_error:
        logger.error(f"[{request_id}] MinIO上传错误: {str(upload_error)}")
        raise CustomMatchingError(
            StatusCode.LAYOUT_PARSING_FAILED,
            f"文件上传过程中发生错误: {str(upload_error)}"
        )

@routes.route('/upload_prompt/', methods=['POST'])
@handle_request_errors
def upload_built_in_prompt_words():
    """上传内置提示词"""
    request_params = get_request_data()
    category = request_params.get('category', '')
    data = request_params.get('data', {})
    # 保存data，至resource目录下
    if category and data:
        with open(f"resource/{category}.json", 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
    # 上传文件至minio
    # 构建MinIO存储路径
    minio_path = f"resource/{category}.json"
    success = upload_file_to_minio(
        minio_client,
        MINIO_BUCKET_NAME,
        minio_path,
        f"resource/{category}.json"
    )
    if not success:
        raise CustomMatchingError(
            StatusCode.LAYOUT_PARSING_FAILED,
            "文件上传失败"
        )
    response_data = {
        "code": StatusCode.SUCCESS.value,
        "message": "上传模板成功",
        "data": data,
        "status": "success"
    }

    return Response(json.dumps(response_data), mimetype='application/json')


@routes.route('/layout_analysis/', methods=['POST'])
@handle_request_errors
def do_layout_analysis_post():
    """POST接口实现前端传来的文件上传的核心逻辑"""
    request_params = get_request_data()
    request_id = request_params.get('requestId') or str(uuid.uuid4()).split('-')[0]
    logger.info(f"[{request_id}] 收到请求")

    processing_start = time.time()

    # 检查文件是否存在
    if 'file' not in request.files:
        raise CustomMatchingError(StatusCode.MISSING_IMAGE, "未提供文件")

    uploaded_file = request.files['file']
    filename, file_ext, file_size = validate_uploaded_file(uploaded_file)

    # 上传文件到MinIO
    local_path = upload_to_minio(uploaded_file, request_id, file_ext)

    try:
        # 重置文件指针到开始位置
        uploaded_file.seek(0)
        # 调用版面分析函数
        result = do_ocr(uploaded_file, request_id)

        # 构造响应
        processing_time = int((time.time() - processing_start) * 1000)
        logger.info(f"[{request_id}] 处理完成，耗时: {processing_time}ms")

        response_data = {
            "code": StatusCode.SUCCESS.value,
            "message": StatusCode.SUCCESS.msg,
            "data": {
                "requestId": request_id,
                "result": result
            },
            "time": processing_time,
            "status": "success"
        }

        return Response(json.dumps(response_data), mimetype='application/json')

    finally:
        # 删除临时文件
        if local_path and local_path.exists():
            local_path.unlink()


@routes.route('/information_extraction/', methods=['POST'])
@handle_request_errors
def do_information_extraction_post():
    """POST接口实现文本信息抽取（流式返回）"""
    request_params = get_request_data()
    file_id = request_params.get('requestId')
    if not file_id:
        raise CustomMatchingError(StatusCode.INVALID_FILE, file_id)

    processing_start = time.time()

    # 获取参数
    model = request_params.get('model', app_config['model'])
    mode = request_params.get('mode', 'prompt')
    prompt_words = request_params.get('prompt_words', '')
    extraction_fields = request_params.get('extraction_fields', [])
    extraction_fields_description = request_params.get('extraction_fields_description', [])
    categories = request_params.get('categories', '')
    # 定义流式响应生成器
    @stream_with_context
    def generate():
        try:
            # 调用main_process的流式版本，获取生成器
            stream_generator = main_process(
                file_id,
                extraction_fields,
                extraction_fields_description,
                prompt_words,
                mode=mode,
                model=model,
                categories=categories,
                stream=True  # 添加stream参数启用流式处理
            )
            final_chunk = None
            # 迭代处理流式输出
            for chunk in stream_generator:
                # 发送SSE格式的chunk
                final_chunk = chunk
                yield f"""data: {json.dumps({
                    'code': StatusCode.SUCCESS.value,
                    'message': 'Streaming...',
                    'data': chunk,
                    'status': 'streaming'
                }, ensure_ascii=False)}\n\n"""

            # 计算处理时间
            processing_time = int((time.time() - processing_start) * 1000)

            # 发送最终完成信号
            yield f"""data: {json.dumps({
                'code': StatusCode.SUCCESS.value,
                'message': StatusCode.SUCCESS.msg,
                'data': final_chunk,
                'predict_time': processing_time,
                'status': 'completed'
            }, ensure_ascii=False)}\n\n"""

            # 发送结束标志
            yield "data: [DONE]\n\n"

        except Exception as e:
            yield f"""data: {json.dumps({
                'code': StatusCode.UNKNOWN_ERROR.value,
                'message': f'处理错误: {str(e)}',
                'status': 'failed'
            }, ensure_ascii=False)}\n\n"""

    # 返回流式响应，使用text/event-stream格式
    return Response(generate(), mimetype='text/event-stream')


@routes.route('/document_extraction/', methods=['POST'])
@handle_request_errors
def do_document_extraction_post():
    """POST接口实现文档信息抽取"""
    request_params = get_request_data()
    request_id = request_params.get('requestId') or str(uuid.uuid4()).split('-')[0]
    logger.info(f"[{request_id}] API请求开始")

    processing_start = time.time()

    # 检查文件是否存在
    if 'file' not in request.files:
        raise CustomMatchingError(StatusCode.MISSING_IMAGE, "未提供文件")

    uploaded_file = request.files['file']

    # 上传文件
    # filename, file_ext, file_size = validate_uploaded_file(uploaded_file)

    # 调用版面分析函数
    ocr_result = do_ocr(uploaded_file, "")

    # 获取参数
    model = request_params.get('model', app_config['model'])
    mode = request_params.get('mode', 'prompt')
    prompt_words = request_params.get('prompt_words', '')
    extraction_fields = request_params.get('extraction_fields', [])
    extraction_fields_description = request_params.get('extraction_fields_description', [])
    categories = request_params.get('categories', '')
    results = main_process(
        request_id,
        extraction_fields,
        extraction_fields_description,
        prompt_words,
        ocr_result=ocr_result,
        mode=mode,
        model=model,
        categories=categories)

    # 构造响应
    processing_time = int((time.time() - processing_start) * 1000)
    logger.info(f"[{request_id}] 处理完成，耗时: {processing_time}ms")

    response_data = {
        "code": StatusCode.SUCCESS.value,
        "message": StatusCode.SUCCESS.msg,
        "data": results,
        "time": processing_time,
        "status": "success"
    }

    return Response(json.dumps(response_data), mimetype='application/json')


def serve():
    """启动Flask服务器"""
    # 注册ocr_routes蓝图
    app.register_blueprint(routes, url_prefix='/gdie')
    app.run(
        host=app_config['service']['host'],
        port=app_config['service']['port'],
        debug=app_config['service']['debug'],
        threaded=app_config['service']['threaded'],
        use_reloader=app_config['service']['use_reloader']
    )


if __name__ == '__main__':
    serve()

