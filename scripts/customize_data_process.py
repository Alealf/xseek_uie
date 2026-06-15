
from typing import List, Dict, Any, Optional, Union
import json
import re

def extract_json_from_text(text: str) -> Union[Dict, List[Dict]]:
    """
    从文本中提取JSON内容，能够处理多个JSON对象和嵌套结构

    Args:
        text: 包含JSON的文本

    Returns:
        提取的JSON对象或对象列表，如果失败则返回错误信息
    """
    # 移除多余的分隔线和标记
    cleaned_text = re.sub(r'-{50,}', '', text)  # 移除长分隔线
    cleaned_text = re.sub(r'\*+JSON\*+', '', cleaned_text)  # 移除JSON标记
    cleaned_text = re.sub(r'```json|```', '', cleaned_text)  # 移除代码块标记

    # 查找所有可能的JSON对象
    json_objects = []
    stack = []
    start_index = -1

    for i, char in enumerate(cleaned_text):
        if char == '{':
            if not stack:
                start_index = i  # 记录JSON开始位置
            stack.append(char)
        elif char == '}':
            if stack:
                stack.pop()
                if not stack and start_index != -1:  # 找到完整的JSON对象
                    json_str = cleaned_text[start_index:i + 1]
                    try:
                        # 尝试直接解析
                        json_obj = json.loads(json_str)
                        json_objects.append(json_obj)
                    except json.JSONDecodeError:
                        # 尝试修复常见问题
                        try:
                            # 修复单引号
                            json_str = json_str.replace("'", '"')
                            # 修复未加引号的键（更精确的匹配）
                            json_str = re.sub(r'([{,]\s*)(\w+)(\s*:)', r'\1"\2"\3', json_str)
                            # 修复末尾逗号
                            json_str = re.sub(r',\s*([}\]])', r'\1', json_str)
                            # 修复缺少逗号的分隔
                            json_str = re.sub(r'"\s*"', '", "', json_str)
                            json_str = re.sub(r'}\s*{', '}, {', json_str)

                            json_obj = json.loads(json_str)
                            json_objects.append(json_obj)
                        except json.JSONDecodeError:
                            # 如果仍然失败，跳过这个对象
                            continue
                    start_index = -1

    # 处理结果
    if not json_objects:
        json_objects = extract_and_fix_json(text)
        return json_objects

    # 如果只有一个JSON对象，直接返回
    if len(json_objects) == 1:
        return json_objects[0]

    # 合并多个JSON对象（如果有相同的键，后面的会覆盖前面的）
    merged_result = {}
    for obj in json_objects:
        if isinstance(obj, dict):
            merged_result.update(obj)

    return merged_result if merged_result else json_objects

def extract_and_fix_json(text: str) -> Dict[str, Any]:
    """
    从包含错误格式 JSON 的文本中提取并修复 JSON 数据

    参数:
        text: 包含错误 JSON 的文本

    返回:
        修复后的 JSON 字典
    """
    print("格式调试:", text)
    # 查找 JSON 对象的开始位置
    start_index = text.find('{')
    if start_index == -1:
        return {"error": "未找到有效的JSON格式内容", "raw_output": text}

    # 提取 JSON 部分（从第一个 { 开始）
    json_part = text[start_index:]

    # 修复常见的 JSON 格式问题
    # 1. 确保所有键和字符串值都有双引号
    json_part = re.sub(r'(\w+)(\s*:\s*)([^",}{]+)(?=[,}])', r'"\1"\2"\3"', json_part)

    # 2. 修复重复的键（保留最后一个值）
    # 首先提取所有键值对
    pattern = r'"([^"]+)"\s*:\s*("[^"]*"|[^,}]*)'
    matches = re.findall(pattern, json_part)

    # 创建键值对字典（后面的键会覆盖前面的）
    kv_pairs = {}
    for key, value in matches:
        # 确保值有引号（如果是字符串）
        if not value.startswith('"') and not value.replace(',', '').replace('.', '').isdigit():
            value = f'"{value}"'
        kv_pairs[key] = value

    # 3. 构建新的 JSON 字符串
    fixed_json = "{" + ", ".join([f'"{k}": {v}' for k, v in kv_pairs.items()]) + "}"

    # 4. 解析为字典
    try:
        return json.loads(fixed_json)
    except json.JSONDecodeError:
        # 如果还有问题，尝试更简单的修复
        fixed_json = re.sub(r',\s*}', '}', fixed_json)  # 移除尾随逗号
        return {"error": "未找到有效的JSON格式内容", "raw_output": fixed_json}


if __name__ == "__main__":
    # 025_e_policy_01
    text1 = "**</字段规则>**\n\n**输出结果**\n\n**{\"证券代码\":600519, \"公司名称\":贵州茅台酒股份有限公司, \"回购方案实施期限\":公司股东大会审议通过回购方案之日起12个月内,预计回购金额\":30亿元（含）～人民币60亿元（含）,回购用途\":减少注册资本,用于员工持股计划或股权激励,用于转换公司可转债,为维护公司价值及股东权益,累计已回购股数\":822,200,股,累计已回购股数占总股本比例\":0.0655%,累计已回购金额\":1,199,883,179.92元,回购方案首次披露日\":2024/9/21,2024年12月28日,2025年2月,1,417.01元/股～"
    print(extract_json_from_text(text1))
    # 004_birth_cert_01
    text2 = "**输出结果**\n**{\"姓名\":于蕊菌, \"性别\":女, \"民族\":汉, \"出生年月\":1990年1月1日, \"住址\":北京市朝阳区, \"出生地点\":江苏省苏州市昆山市, \"出生孕周\":39周, \"出生体重\":3750克, \"出生身长\":50厘米, \"出生时间\":2016年年6月, \"出生地\":江苏省苏州市昆山市, \"出生地点\":北京市朝阳区, \"出生地点\":江苏省苏州市昆山市, \"出生时间\":2016年年6月, \"出生地\":江苏省苏州市昆山市, \"出生时间\":2016年年6月, \"出生地\":江苏省苏州市昆山市, \"出生时间\":2016年年6月, \"出生地\":江苏省苏州市昆山市, \"出生时间\":2016年年6月, \""
    print(extract_json_from_text(text2))
    # 004_birth_cert_01
    text3 = "**<待处理文本>**\n**</待处理文本>**\n\n**输出结果**\n\n**{\"姓名\":张三, \"性别\":男, \"出生年月\":1990年1月1日, \"住址\":北京市朝阳区, \"民族\":汉族, \"出生时间\":8月11日8时57分, \"出生体重\":2980, \"出生孕周\":37, \"出生地点\":武汉市, \"出生身长\":50厘米, \"有效身份证件号码\":420802197112021743, \"有效身份证件号码\":420106195809144098, \"出生时间\":1990年1月1日, \"民族\":汉族, \"出生地点\":武汉市, \"出生时间\":8月11日8时57分, \"出生地点\":武汉市,"
    print(extract_json_from_text(text3))
    # 004_birth_cert_01
    text4 = "**<待处理文本>**\n**</待处理文本>**\n\n**输出结果**\n\n**{\"姓名\":张三, \"性别\":男, \"出生年月\":1990年1月1日, \"住址\":北京市朝阳区, \"民族\":汉族, \"出生时间\":8月11日8时57分, \"出生体重\":2980, \"出生孕周\":37, \"出生地点\":武汉市, \"出生身长\":50厘米, \"有效身份证件号码\":420802197112021743, \"有效身份证件号码\":420106195809144098, \"出生时间\":1990年1月1日, \"民族\":汉族, \"出生地点\":武汉市, \"出生时间\":8月11日8时57分, \"出生地点\":武汉市, \"出生时间\":1990年1月1日, \"出生地点\":武汉市, \"出生时间\":8月11日8时57分, \"出生地点\":武汉市, \"出生时间\":1990年1月1日, \"出生地点\":武汉市, \"出生时间\":8月11日8时57分, \"出生地点\":武汉市, \"出生时间\":1990年1月1日, \"出生地点\":武汉市, \"出生时间\":8月11日8时57分, \"出生地点\":武汉市, \"出生时间\":1990年1月1日, \"出生地点\":武汉市, \"出生时间\":8月11日8时57分, \"出生地点\":武汉市, \"出生时间\":1990年1月1日, \"出生地点\":武汉市, \"出生时间\":8月11日8时57分, \"出生地点\":武汉市, \"出生时间\":1990年1月1日, \"出生地点\":武汉市, \"出生时间\":8月11日8时57分, \"出生地点\":武汉市, \"出生时间\":1990年1月1日, \"出生地点\":武汉市, \"出生时间\":8月11日8时57分, \"出生地点\":武汉市, \"出生时间\":1990年1月1日"
    print(extract_json_from_text(text4))
    text5 = "**<待处理文本>**\n**</待处理文本>**\n\n**输出结果**\n\n**{'姓名': '于蕊菌', '性别': '女', '民族': '汉', '出生年月': '1990年1月1日', '住址': '北京市朝阳区', '出生地点': '江苏省苏州市昆山市', '出生孕周': '39周', '出生体重': '3750克', '出生身长': '50厘米', '出生时间': '2016年年6月', '出生地': '江苏省苏州市昆山市'}"
    print(extract_json_from_text(text5))
    text6 = "{\"核准号\":J6020003467004,编号：5810-03135194,开户公司名称：东莞市大岭山镇杨屋第十二股份经济合作社,存款帐户：无,法定代表人：无,开户银行名称：无,开户账号：无}"
    print(extract_json_from_text(text6))

