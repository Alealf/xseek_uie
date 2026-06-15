import json
import os

LLM_PROMPT = """Please structure this text and output the corresponding field results as required"""

def get_path(file_dir):
    import os
    import sys
    """获取程序所在目录（打包后为exe所在目录）"""
    if getattr(sys, 'frozen', False):  # 判断是否打包
        base_path = os.path.dirname(sys.executable)  # 打包后返回exe所在目录
    else:
        base_path = os.path.dirname(os.path.abspath(__file__))  # 开发环境返回脚本目录
    return os.path.join(base_path, file_dir)


class PromptDataProcessor:
    def __init__(self, directory):
        data = []
        for filename in os.listdir(directory):
            if filename.endswith('.json'):
                file = os.path.join(directory, filename)
                with open(file, 'r', encoding='utf-8') as f:
                    data.append(json.load(f))
        self.data = data
        # 创建类别名称到索引的映射，提高查找效率
        self.category_index = {item["category_name"]: idx for idx, item in enumerate(data)}

    def get_all_categories(self):
        """获取所有类别的category_name列表"""
        return list(self.category_index.keys())

    def get_prompts_by_category(self, category_name):
        """根据category_name获取所有的prompt字典列表"""
        if category_name in self.category_index:
            idx = self.category_index[category_name]
            return self.data[idx].get("prompts", LLM_PROMPT)
        return LLM_PROMPT

    def get_keywords_by_category(self, category_name):
        """根据category_name获取所有的keyword列表"""
        if category_name in self.category_index:
            idx = self.category_index[category_name]
            return [prompt["keyword"] for prompt in self.data[idx]["schema"]]
        return []

    def get_description_by_category(self, category_name):
        if category_name in self.category_index:
            idx = self.category_index[category_name]
            return [prompt.get("description", "") for prompt in self.data[idx]["schema"]]
        return []

    def get_description_by_keyword(self, category_name, keyword):
        """根据category_name和keyword获取对应的description"""
        prompts = self.get_prompts_by_category(category_name)
        for prompt in prompts:
            if prompt["keyword"] == keyword:
                return prompt["description"]
        return None

PromptData = PromptDataProcessor(get_path('../resource/'))

# 使用示例
if __name__ == "__main__":
    # 获取所有类别
    categories = PromptData.get_all_categories()
    print("所有类别:", categories)

    # 根据类别获取关键字
    household_keywords = PromptData.get_keywords_by_category("005_marriage_cert_01")
    print("户口本的关键字:", household_keywords)

    # 根据类别获取描述
    household_descriptions = PromptData.get_description_by_category("出生证明")
    print("户口本的描述:", household_descriptions)

    # 获取特定关键字的描述
    description = PromptData.get_prompts_by_category("身份证")
    print("身份证的描述:", description)

