def convert_to_desired_format(data_list):
    # 定义目标顺序
    # 提取类别名称
    category_name = data_list[0]

    # 处理关键字列表，替换“出生”为“出生日期”
    keywords = []
    for item in data_list[1:]:
        keywords.append(item)

    # 按照目标顺序构建关键字字典列表
    prompts = []
    for keyword in keywords:
        prompts.append({"keyword": keyword})

    # 构建最终输出字典
    output_dict = {
        "category_name": category_name,
        "prompts": prompts
    }

    return output_dict

# 打印结果
import json
# 示例输入数据
input_data = ["008_check_01", '发票号码', '社会保障号', '病历号', '住院号', '医院类型', '日期', '科室', '姓名', '性别', '医保统筹_公医记账', '个人缴费', '结算方式', '医药费_西药', '医药费_诊查费', '医药费_治疗费', '医药费_其他', '预交款', '补收', '退款', '欠费', '合计人民币_大写', '合计人民币_小写', '备注']
path = '008_check_01.json'
result = convert_to_desired_format(input_data)
with open(path, 'w', encoding='utf-8') as file:
    json.dump(result, file, ensure_ascii=False, indent=4)

# 广东省医疗收费票据

