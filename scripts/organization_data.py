import json
import os
import re

from bs4 import BeautifulSoup
from typing import Dict, List, Any

from scripts.format_ocr_process import add_ocr_to_result, process_ocr_text


def remove_english_words(text):
    """
    剔除字符串中的英文单词
    保留中文、数字和符号，特别处理中英文混合的情况
    """
    # 匹配英文单词（可能包含数字和连字符）
    pattern = r'\b[a-zA-Z\-]+\b'
    # 替换英文单词为空字符串
    result = re.sub(pattern, '', text)
    # 清理多余的空格和特殊字符
    result = re.sub(r'\s+', ' ', result)  # 多个空格合并为一个
    result = re.sub(r'^\s+|\s+$', '', result)  # 去除首尾空格
    result = re.sub(r'\s+([.,!?;:()（）【】\[\]])', r'\1', result)  # 去除标点前的空格
    return result

class ContentProcessor:
    """文本内容处理器"""

    def __init__(self, data: List[Dict[str, Any]]):
        self.document_data = sorted(data, key=lambda x: (x['page'], x['bbox'][1]))
        self.result = []
        # 定义不同category类型的处理器映射
        self.processors = {
            "paragraph_title": self.process_paragraph_title, # 段落标题
            "table": self.process_table, # 表格
            "image": self.process_image, # 图片
            "text": self.process_text, # 普通文本
            "abstract": self.process_abstract, # 摘要
            "content": self.process_content, # 正文
            "figure_title": self.process_figure_title, # 图标题
            "formula": self.process_formula, # 公式
            "reference": self.process_reference, # 参考文献
            "doc_title": self.process_doc_title, # 文档标题
            "footnote": self.process_footnote, # 脚注
            "header": self.process_header, # 页眉
            "algorithm": self.process_algorithm, # 算法
            "footer": self.process_footer, # 页脚
            "number": self.process_number, # 页号
            "seal": self.process_seal, # 印章
            "chart": self.process_chart, # 图表
            "formula_number": self.process_formula_number, # 公式编号
            "aside_text": self.process_aside_text, # 侧栏文本
            "reference_content": self.process_reference_content, # 参考内容
        }

    def process_paragraph_title(self, item):
        """处理段落标题类型的项"""
        self.result.append(f"段落标题: 【{item.get('text', '')}】\n")

    def process_table(self, item):
        """处理表格类型的文本"""
        text = item.get('text', '')
        soup = BeautifulSoup(text, 'html.parser')
        table = soup.find('table')
        if not table:
            return self.result.append(text)  # 如果不是有效的表格，返回原始文本

        # 提取表格内容
        table_text = "表格:【 \n"
        for row in table.find_all('tr'):
            row_text = []
            for cell in row.find_all(['td', 'th']):
                cell_text = cell.get_text(strip=True)
                cell_text = remove_english_words(cell_text)
                if cell_text:  # 只添加非空单元格
                    row_text.append(cell_text.replace(" ", ""))

            if row_text:  # 只添加非空行
                table_text += "|".join(row_text) + "\n"

        table_text += "】\n"
        self.result.append(table_text)

    def process_image(self, item):
        """处理图片类型的项"""
        self.result.append(f"图片：【{item.get('text', '')}】\n")

    def process_text(self, item):
        """处理普通文本类型的项（默认处理器）"""
        item = process_ocr_text(item)  ## 考虑处理ocr文本
        text = item.get('text', '')
        self.result.append(f"{text}\n")

    def process_abstract(self, item):
        """处理摘要类型的项"""
        self.result.append(f"摘要:【 {item.get('text', '')}】\n")

    def process_content(self, item):
        """处理正文类型的项"""
        self.result.append(f" {item.get('text', '')}\n")

    def process_figure_title(self, item):
        """处理图标题类型的项"""
        pass

    def process_formula(self, item):
        """处理公式类型的项"""
        self.result.append(f"公式:【 {item.get('text', '')}】\n")

    def process_reference(self, item):
        """处理参考文献类型的项"""
        self.result.append(f"参考文献:【 {item.get('text', '')}】\n")

    def process_doc_title(self, item):
        """处理标题类型的项"""
        self.result.append(f"标题:【 {item.get('text', '')}】\n")

    def process_footnote(self, item):
        """处理脚注类型的项"""
        self.result.append(f"注:【 {item.get('text', '')}】\n")

    def process_header(self, item):
        """处理章节标题类型的项"""
        self.result.append(f"章节:【 {item.get('text', '')}】\n")

    def process_algorithm(self, item):
        """处理算法类型的项"""
        self.result.append(f"算法:【 {item.get('text', '')}】\n")

    def process_footer(self, item):
        """处理页脚类型的项"""
        self.result.append(f"**页码: 【{item.get('text', '')}】\n")

    def process_number(self, item):
        """处理编号类型的项"""
        self.result.append(f"页号: 【{item.get('text', '')}】\n")

    def process_seal(self, item):
        """处理印章类型的项"""
        self.result.append(f"【印章: {item.get('text', '')}】\n")

    def process_chart(self, item):
        """处理图表类型的项"""
        self.result.append(f"图表:【 {item.get('text', '')}】\n")

    def process_formula_number(self, item):
        """处理公式编号类型的项"""
        self.result.append(f"公式编号:【 {item.get('text', '')}】\n")

    def process_aside_text(self, item):
        """处理侧栏文本类型的项"""
        self.result.append(f"侧栏文本:【 {item.get('text', '')}】\n")

    def process_reference_content(self, item):
        """处理参考内容类型的项"""
        self.result.append(f"参考内容:【 {item.get('text', '')}】\n")

    def extract_text(self):
        """提取所有项的文本内容"""
        for item in self.document_data:
            category = item["category"]
            # 获取对应的处理器，如果没有则使用默认处理器
            self.processors.get(category, self.process_text)(item)
        return ''.join(self.result)

    def extract_ocr(self):
        """提取所有项的ocr文本内容"""
        n = 0
        result = 'OCR items:\n'
        _ocr_result = {}
        for item in self.document_data:
            category = item.get("category", "")
            if category == 'image' or category == 'seal':
                continue
            item = process_ocr_text(item)  ## 考虑处理ocr文本
            ocr = item.get('ocr', [])
            # 获取对应的处理器，如果没有则使用默认处理器
            for _item in ocr:
                text = f"{n}:{_item.get('text', '')}\n"
                _ocr_result[n] = _item
                result += text
                n += 1
        return result, _ocr_result


def load_document_data(directory: str) -> tuple[list[Any], str, list[Any]]:
    # 遍历目录下的json文件
    combined_list = []
    ocr_result = []
    # 获取目录下所有文件
    for filename in os.listdir(directory):
        if filename.endswith('.json') and filename.startswith('ocr'):
            # 从文件名中提取页码
            file = os.path.join(directory, filename)
            with open(file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            data = add_ocr_to_result(data)
            combined_list += data.get('result', [])
            ocr_result += data.get('ocr', [])

    return sorted(combined_list, key=lambda x: x['page']), ocr_result


def process_pages(data):
    # 定义需要排除的特殊类别
    exclude_categories = {"header", "footer", "number"}

    # 辅助函数：获取页面中最后一个非排除类别的项
    def get_last_valid_item(_page):
        for _item in reversed(_page):
            if _item['category'] not in exclude_categories:
                return _item
        return None  # 页面中没有有效项

    # 辅助函数：获取页面中第一个非排除类别的项
    def get_first_valid_item(_page):
        for _item in _page:
            if _item['category'] not in exclude_categories:
                return _item
        return None  # 页面中没有有效项

    # 将列表数组按照指定的常数进行合并
    def merge_lists(_data):
        if not _data:
            return []

        result = []
        for merged in _data:
            result.extend(merged)

        return result


    # 按页码分组
    page_dict = {}
    for item in data:
        page = item['page']
        if page not in page_dict:
            page_dict[page] = []
        page_dict[page].append(item)

    # 按页码排序
    sorted_pages = sorted(page_dict.items(), key=lambda x: x[0])
    page_lists = [page_data for (page_num, page_data) in sorted_pages]

    # 合并相邻页的相同类别有效项
    i = 0
    while i < len(page_lists) - 1:
        current_page = page_lists[i]
        next_page = page_lists[i + 1]

        # 确保当前页和下一页都不为空
        if current_page and next_page:
            # 获取有效比较项
            current_last = get_last_valid_item(current_page)
            next_first = get_first_valid_item(next_page)

            # 只有当两边都有有效项且类别相同时才合并
            if current_last and next_first and current_last['category'] == next_first['category']:
                # 找到下一页中有效项的索引
                next_first_index = next_page.index(next_first)
                # 移动有效项到当前页的有效位置（当前有效项之后）
                item_to_move = next_page.pop(next_first_index)
                current_last_index = current_page.index(current_last)
                current_page.insert(current_last_index + 1, item_to_move)

                # 如果下一页为空，从列表中移除
                if not next_page:
                    page_lists.pop(i + 1)
                # 不增加i，继续检查当前页与新的下一页
            else:
                i += 1
        else:
            i += 1

    # 按最大处理页数合并每页数据数据
    page_lists = merge_lists(page_lists)

    return page_lists



if  __name__ == "__main__":
    file_path = '../raw_results/6e031058'
    document_data, categories, ocr_result = load_document_data(file_path)
    # print(categories)
    # print(process_pages(document_data))
    res = process_pages(document_data)
    # print(ContentProcessor(res).extract_text())
    print(ContentProcessor(res).extract_ocr()[0])
    print(ContentProcessor(res).extract_ocr()[1])
    # print('---')
    # print(adjust_qwen_ocr_no(ocr_result))