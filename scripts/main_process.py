import json
import os
from typing import List

from logger_setup import logger
from scripts.format_ocr_process import add_ocr_to_result
from scripts.inference_process import extract_information_qwen_keyword, extract_information_qwen_prompt
from scripts.organization_data import load_document_data, process_pages
from scripts.prompt_manager import PromptData
from server.minio_server import download_file_from_minio, upload_file_to_minio, minio_client, MINIO_BUCKET_NAME


def get_path(file_id):
    import os
    import sys
    """获取程序所在目录（打包后为exe所在目录）"""
    if getattr(sys, 'frozen', False):  # 判断是否打包
        base_path = os.path.dirname(sys.executable)  # 打包后返回exe所在目录
    else:
        base_path = os.path.dirname(os.path.abspath(__file__))  # 开发环境返回脚本目录
    return str(os.path.join(base_path, file_id))


def parse_document_data(file_id, ocr_result):
    """加载文档数据，优先使用提供的OCR结果"""
    if not ocr_result and file_id:
        # 从MinIO下载文件
        file_path = get_path(f'../raw_results/{file_id}')
        download_success = download_file_from_minio(
            minio_client, MINIO_BUCKET_NAME, file_id, file_path
        )

        if not download_success:
            raise FileNotFoundError(f'File {file_id} not found in MinIO')

        return load_document_data(file_path)

    elif ocr_result:
        # 使用提供的OCR结果
        ocr_result = add_ocr_to_result(ocr_result)
        return ocr_result.get('result', []), ocr_result.get('ocr', '')

    else:
        raise ValueError("Either file_id or ocr_result must be provided")


def prepare_extraction_config(mode: str, category: str, key_words: List[str], key_words_description:List[str], prompt_words: str):
    """准备提取配置和说明"""
    if mode == 'prompt':
        if prompt_words == '':
            prompt_words = PromptData.get_prompts_by_category(category)
        elif prompt_words == '请结构化这个文档，并用 JSON 格式返回':
            prompt_words = "Your core task is to accurately identify, classify, and extract all meaningful entities from any given text, ensuring no critical entities are missed and no false positives are include.If the text is in Chinese, use Chinese labels for the entities."
        else:
            prompt_words = prompt_words
        return prompt_words, [], []
    elif mode == 'key_word':
        if len(key_words) == 0:
            extraction_fields = PromptData.get_keywords_by_category(category)
            explains = PromptData.get_description_by_category(category)
        else:
            extraction_fields = key_words
            explains = key_words_description
        return "", extraction_fields, explains
    else:
        raise ValueError(f"Invalid mode: {mode}")


def extract_information_from_pages(mode, documents, ocr, prompt, fields, explains, models, stream=False):
    """从所有页面提取信息"""
    # 根据模式选择对应的提取函数和参数
    _model = models.split('/')[0]
    try:
        if mode == 'prompt':
            extract_func = extract_information_qwen_prompt
            func_kwargs = {'prompt': prompt, 'stream': stream}
        elif mode == 'key_word':
            extract_func = extract_information_qwen_keyword
            func_kwargs = {'schema': fields, 'explain': explains, 'stream': stream}
        else:
            raise ValueError(f"Invalid mode: {mode} or models: {models}")
    except Exception as e:
        raise ValueError(f"Error in extract_information_from_pages: {e}")

    # 执行提取
    if stream:
        # 流式模式返回生成器
        return extract_func(documents, **func_kwargs)
    else:
        # 非流式模式返回列表
        extraction_list = []
        extraction_result = extract_func(documents, **func_kwargs)
        extraction_list.append(extraction_result)
        return extraction_list


def merge_dicts(dict_list):
    """
    合并具有相同键的字典项，根据规则选择最佳值
    规则:
    1. 优先选择文本不为"无相应实体"的项
    2. 在多个有效项中，选择置信度(confidence)最高的项
    Args:
        dict_list: 包含多字典的列表
    Returns:
        合并后的字典
    """
    merged = {}

    # 遍历所有字典
    for d in dict_list:
        for key, value in d.items():
            # 如果键不存在于合并结果中，直接添加
            if key not in merged:
                merged[key] = value
                continue

            # 获取当前合并结果中的值和当前值
            current_value = merged[key]
            new_value = value

            # 规则1: 优先选择文本不为"无相应实体"的项
            if current_value['text'] == "无相应实体" and new_value['text'] != "无相应实体":
                merged[key] = new_value
            elif current_value['text'] != "无相应实体" and new_value['text'] == "无相应实体":
                # 保持当前值不变
                pass
            elif current_value['text'] != "无相应实体" and new_value['text'] != "无相应实体":
                # 规则2: 选择置信度更高的项
                if new_value['confidence'] > current_value['confidence']:
                    merged[key] = new_value
    return merged


def save_and_upload_results(file_id, extraction_results):
    """保存并上传结果到MinIO"""
    # 确保目录存在
    output_dir = get_path(f'../raw_results/{file_id}')
    os.makedirs(output_dir, exist_ok=True)

    # 保存结果到本地
    output_path = os.path.join(output_dir, f'inference_{file_id}.json')
    with open(output_path, 'w', encoding='utf-8') as file:
        # noinspection PyTypeChecker
        json.dump(extraction_results, file, ensure_ascii=False, indent=4)

    # 上传到MinIO
    upload_success = upload_file_to_minio(
        minio_client, MINIO_BUCKET_NAME, f'{file_id}/inference_{file_id}.json', output_path
    )

    if not upload_success:
        raise FileNotFoundError(f'Failed to upload results for file {file_id}')


def main_process(file_id: str, key_words: List[str], key_words_description: List[str], prompt_words: str,
                 ocr_result=None, mode='key_word', model='paddlenlp/PP-UIE-0.5B', categories="", stream=False):
    """
    处理文档提取任务的主函数
    Args:
        file_id: 文件标识符
        key_words: 需要提取的字段列表
        key_words_description: 提取字段描述
        prompt_words: 自定义信息
        ocr_result: 可选的OCR结果数据
        mode: 处理模式，key_word或prompt
        model: 使用的模型名称
        categories: 内置模板类型
        stream: 是否启用流式输出
    Returns:
        若stream=True返回生成器，否则返回提取结果字典
    """
    try:
        # 1. 读取和解析文档数据
        document_datas, ocr_result = parse_document_data(file_id, ocr_result)

        # 2. 处理文档信息合并跨页文档
        document_datas = process_pages(document_datas)

        # 3. 处理key_word文本分类和prompt_word提示信息
        prompts, fields, explains = prepare_extraction_config(mode, categories, key_words, key_words_description,
                                                              prompt_words)

        # 4. 执行信息抽取（传递stream参数）
        extraction_result = extract_information_from_pages(
            mode, document_datas, ocr_result, prompts, fields, explains, model, stream
        )

        # 如果是流式模式，直接返回生成器
        if stream:
            return extraction_result

        # 5. 整理结果（非流式模式）
        extraction_results = merge_dicts(extraction_result)

        # 6. 保存并上传结果
        # save_and_upload_results(file_id, extraction_results)

        return extraction_results

    except FileNotFoundError as e:
        raise FileNotFoundError(f"文件处理失败: 文件[{file_id}]不存在 - {str(e)}") from e
    except ValueError as e:
        raise ValueError(f"参数错误: 文件[{file_id}]处理参数无效 - {str(e)}") from e
    except Exception as e:
        logger.error(f"文件[{file_id}]处理失败", exc_info=True)
        raise Exception(f"文件[{file_id}]处理异常 - {str(e)}") from e


if __name__ == '__main__':
    schemas = ["户号", "姓名", "出生地", "籍贯", "文化程度", "公民身份证件编号", "何时由何地迁来本市(县)",
               "何时由何地迁来本址", "登记日期"]
    main_process('2cbcc094', schemas, mode='prompt', model='paddlenlp/PP-UIE-0.5B')
