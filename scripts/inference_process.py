import difflib
from typing import Dict, List, Optional, Any
from scripts.Qwen_customize import qwen_customize_extract_stream, qwen_customize_extract
from scripts.Qwen_instruct import qwen_instruct_extract_stream, qwen_instruct_extract
from scripts.organization_data import ContentProcessor




def find_ocr_bounding(data: Dict, search_index: List[int], texts) -> Optional[List[List[float]]]:
    """
    在数据中查找包含指定文本的边界框，通过匹配文本相似度找到最合适的项

    Args:
        data: ocr字典结果
        search_index: 所属序号列表
        texts: 要匹配的文本
    Returns:
        边界框，如果未找到则返回None
    """

    if not search_index or not data:
        return None

    search_index = list(set(search_index))

    # 将texts统一处理为字符串
    if isinstance(texts, list):
        target_text = " ".join(str(t) for t in texts)
    else:
        target_text = str(texts)

    target_text = target_text.lower().strip()
    # 情况0: search_index长度为0，需要匹配相似度最高的一项

    # 情况1: search_index长度为1，需要匹配前后项
    if len(search_index) == 1:
        index = search_index[0]
        current_item = data.get(index, {})

        # 首先检查当前项是否有文本交集
        if current_item and 'text' in current_item and 'bbox' in current_item:
            current_text = current_item['text'].lower().strip()

            # 检查当前项文本与目标文本是否有交集
            if (current_text in target_text or
                    target_text in current_text or
                    any(word in target_text for word in current_text.split()) or
                    any(word in current_text for word in target_text.split())):
                return [current_item['bbox']]

        # 如果没有交集，则获取前后项作为候选
        candidates = []

        # 获取当前项及其前后项作为候选
        for offset in [-1, 0, 1]:
            candidate_index = index + offset
            if candidate_index in data:
                item = data[candidate_index]
                if item and 'text' in item and 'bbox' in item:
                    candidates.append({
                        'index': candidate_index,
                        'text': item['text'].lower().strip(),
                        'bbox': item['bbox']
                    })

        if not candidates:
            return None

        # 计算每个候选的相似度得分
        best_candidate = None
        best_score = 0

        for candidate in candidates:
            candidate_text = candidate['text']
            similarity = difflib.SequenceMatcher(
                None, target_text, candidate_text
            ).ratio()

            if similarity > best_score:
                best_score = similarity
                best_candidate = candidate

        # 返回相似度最高的候选
        if best_candidate and best_score > 0.3:  # 设置相似度阈值
            return [best_candidate['bbox']]
        else:
            return None

    # 情况2: search_index长度>1，获取所有包含在texts中的项
    else:
        matched_bboxes = []

        for index in search_index:
            item = data.get(index, {})
            if not item or 'text' not in item or 'bbox' not in item:
                continue

            item_text = item['text'].lower().strip()

            # 检查文本是否完全包含在目标文本中
            if item_text in target_text:
                matched_bboxes.append(item['bbox'])
                continue

            # 对于开头或结尾的项，检查部分匹配
            # 检查目标文本是否以该项文本开头
            if target_text.startswith(item_text):
                matched_bboxes.append(item['bbox'])
                continue

            # 检查目标文本是否以该项文本结尾
            if target_text.endswith(item_text):
                matched_bboxes.append(item['bbox'])
                continue

            # 检查该项文本是否以目标文本开头或结尾（部分包含）
            if item_text.startswith(target_text) or item_text.endswith(target_text):
                matched_bboxes.append(item['bbox'])
                continue

        return matched_bboxes



def process_single_field(field_data, ocr_data):
    """
    辅助函数：处理单个字段的结构化转换，提取重复逻辑
    :param field_data: 单个字段的原始数据（如source_data["data"]下的某一项）
    :param ocr_data: 全局OCR数据，用于获取边界框和页码
    :return: 单个字段的结构化结果（含text、bounding_box、confidence、page）
    """
    text = field_data.get('value', '')
    ocr_indices = field_data.get('ocr_indices', [])
    confidence = field_data.get('confidence', 0.0)

    # 安全获取边界框
    bounding_box = find_ocr_bounding(ocr_data, ocr_indices, text) if ocr_indices else None
    # 安全获取页码
    page_num = 0
    if ocr_indices and 0 <= ocr_indices[0] < len(ocr_data):
        page_num = ocr_data[ocr_indices[0]].get('page', 0)

    return {
        "text": text,
        "bounding_box": bounding_box,
        "confidence": confidence,
        "page": page_num
    }


def non_streaming_result_format(source_data, ocr_data):
    """非流式结果格式化（原逻辑保留，调用辅助函数）"""
    structured_results = {}
    data = source_data.get("data", {})

    # 遍历所有字段，调用辅助函数处理
    for field_name, field_data in data.items():
        structured_results[field_name] = process_single_field(field_data, ocr_data)

    return structured_results


def streaming_result_format(source_data, ocr_data):
    """流式结果格式化（原逻辑保留，调用辅助函数）"""
    structured_results = {}
    field_name = source_data.get("field", "")
    data = source_data.get("data", {})
    status = source_data.get("status", "partial")

    if status == "partial":
        # 处理单个部分结果，调用辅助函数
        structured_results[field_name] = process_single_field(data, ocr_data)
    elif status == "complete":
        # 处理完整结果（注意内层data路径：data.get("data", {})），调用辅助函数
        complete_data = data.get("data", {})
        for field_name, field_data in complete_data.items():
            structured_results[field_name] = process_single_field(field_data, ocr_data)
    else:
        structured_results["error"] = data

    return structured_results


def extract_information_qwen_keyword(documents, schema, explain, stream=False):
    """使用Qwen模型进行关键词模式的信息提取"""
    # 合并所有文档内容
    extracted_texts, ocr_data = ContentProcessor(documents).extract_ocr()
    print("提取文本内容：", extracted_texts)
    print("信息抽取的字段列表：", schema)
    print("字段解释：", explain)
    print("提取文本ocr：", ocr_data)

    if stream:
        # 流式处理 - 返回生成器
        def generate_chunks():
            # 调用Qwen的流式提取方法
            # 这里假设我们创建了一个流式版本的提取函数
            for chunk in qwen_instruct_extract_stream(schema, explain, extracted_texts):
                yield streaming_result_format(chunk, ocr_data)

        return generate_chunks()
    else:
        # 非流式处理
        result = qwen_instruct_extract(schema, explain, extracted_texts)
        return non_streaming_result_format(result, ocr_data)


def extract_information_qwen_prompt(documents, prompt, stream=False):
    """使用Qwen模型进行提示词模式的信息提取"""
    # 合并所有文档内容
    extracted_texts, ocr_data = ContentProcessor(documents).extract_ocr()
    print("提取文本内容：", extracted_texts)
    print("信息抽取的字段列表：", prompt)
    print("提取文本ocr：", ocr_data)
    if stream:
        # 流式处理 - 返回生成器
        def generate_chunks():
            # 调用Qwen的流式提取方法
            # 这里假设我们创建了一个流式版本的提取函数
            for chunk in qwen_customize_extract_stream(prompt, extracted_texts):
                yield streaming_result_format(chunk, ocr_data)

        return generate_chunks()
    else:
        # 非流式处理
        from scripts.Qwen_customize import qwen_customize_extract
        result = qwen_customize_extract(prompt, extracted_texts)
        return non_streaming_result_format(result, ocr_data)








