import math
from typing import List, Dict, Any


class CoordinateComparator:
    """坐标比较器，用于判断元素之间的空间关系（同行、相邻、同列）"""

    @staticmethod
    def same_line(point1, point2, ratio=0.5):
        """判断两个元素是否在同一行"""
        l1, _, r1, _ = CoordinateComparator._item_box(point1)
        l2, _, r2, _ = CoordinateComparator._item_box(point2)
        width1 = r1 - l1
        width2 = r2 - l2

        # 处理垂直线情况（边界框宽度为0）
        if width1 == 0 or width2 == 0:
            return CoordinateComparator._vertical_line_check(point1, point2, ratio)

        # 根据实际宽度选择比较顺序
        if width1 > width2:
            return CoordinateComparator._calculate_line_projection(point1, point2, ratio)
        return CoordinateComparator._calculate_line_projection(point2, point1, ratio)

    @staticmethod
    def _calculate_line_projection(larger_quad, smaller_quad, ratio):
        """计算较大元素在较小元素区域的投影"""
        top_a, top_b, bottom_a, bottom_b = CoordinateComparator._get_line_equations(larger_quad)

        # 处理边线垂直情况
        if top_a is None or bottom_a is None:
            return CoordinateComparator._handle_vertical_projection(larger_quad, smaller_quad, ratio)

        # 获取较小元素的边界
        s_left, s_top, s_right, s_bottom = CoordinateComparator._item_box(smaller_quad)

        # 计算投影边界
        try:
            proj_top = top_a * s_left + top_b
            proj_bottom = bottom_a * s_right + bottom_b
        except TypeError:
            return CoordinateComparator._handle_vertical_projection(larger_quad, smaller_quad, ratio)

        # 确定投影范围
        proj_lower = min(proj_top, proj_bottom)
        proj_upper = max(proj_top, proj_bottom)

        # 计算垂直重叠
        overlap_top = max(proj_lower, s_top)
        overlap_bottom = min(proj_upper, s_bottom)
        overlap = max(overlap_bottom - overlap_top, 0)

        # 计算最小高度
        min_height = min(proj_upper - proj_lower, s_bottom - s_top)
        return overlap >= ratio * min_height if min_height > 0 else False

    @staticmethod
    def _get_line_equations(quad):
        """获取四边形上下边线的直线方程"""
        # 上边线（左上到右上）
        top_left = quad[0]
        top_right = quad[1]
        dx_top = top_right[0] - top_left[0]
        dy_top = top_right[1] - top_left[1]

        if dx_top != 0:
            top_slope = dy_top / dx_top
            top_intercept = top_left[1] - top_slope * top_left[0]
        else:
            # 垂直线
            top_slope = top_intercept = None

        # 下边线（右下到左下）
        bottom_right = quad[2]
        bottom_left = quad[3]
        dx_bottom = bottom_left[0] - bottom_right[0]
        dy_bottom = bottom_left[1] - bottom_right[1]

        if dx_bottom != 0:
            bottom_slope = dy_bottom / dx_bottom
            bottom_intercept = bottom_right[1] - bottom_slope * bottom_right[0]
        else:
            # 垂直线
            bottom_slope = bottom_intercept = None

        return top_slope, top_intercept, bottom_slope, bottom_intercept

    @staticmethod
    def _handle_vertical_projection(larger_quad, smaller_quad, ratio):
        """处理垂直边线的投影判断"""
        vertical_x, y_min, y_max = CoordinateComparator._get_vertical_properties(larger_quad)
        if vertical_x is None:
            return False

        # 较小元素边界
        s_left, s_top, s_right, s_bottom = CoordinateComparator._item_box(smaller_quad)

        # X坐标检查
        if not (s_left <= vertical_x <= s_right):
            return False

        # Y轴重叠检查
        overlap_top = max(y_min, s_top)
        overlap_bottom = min(y_max, s_bottom)
        overlap = max(overlap_bottom - overlap_top, 0)

        return overlap >= ratio * min(y_max - y_min, s_bottom - s_top)

    @staticmethod
    def _get_vertical_properties(quad):
        """获取垂直元素的特征参数"""
        left, _, right, _ = CoordinateComparator._item_box(quad)
        if right - left > 1e-5:  # 非垂直元素
            return None, 0, 0

        # 收集所有y坐标
        y_cords = [quad[i][1] for i in range(4)]
        return (left + right) / 2, min(y_cords), max(y_cords)

    @staticmethod
    def _vertical_line_check(quad1, quad2, ratio):
        """处理垂直元素间的比较"""
        v1 = CoordinateComparator._get_vertical_properties(quad1)
        v2 = CoordinateComparator._get_vertical_properties(quad2)

        # 至少一个不是垂直元素
        if not v1 and not v2:
            return False

        # 提取参数
        x1, y1_min, y1_max = v1 if v1 else (None, 0, 0)
        x2, y2_min, y2_max = v2 if v2 else (None, 0, 0)

        # 双垂直元素比较
        if x1 is not None and x2 is not None:
            if abs(x1 - x2) > 1e-5:
                return False
            overlap = max(y1_min, y2_min) - min(y1_max, y2_max)
            return overlap >= ratio * min(y1_max - y1_min, y2_max - y2_min)

        # 单垂直元素比较
        vertical_quad, normal_quad = (quad1, quad2) if v1 else (quad2, quad1)
        x_v, yv_min, yv_max = v1 if v1 else v2

        # 检查非垂直元素的边界
        n_left, n_top, n_right, n_bottom = CoordinateComparator._item_box(normal_quad)
        if not (n_left <= x_v <= n_right):
            return False

        # 计算Y轴重叠
        overlap = max(yv_min, n_top) - min(yv_max, n_bottom)
        return overlap >= ratio * min(yv_max - yv_min, n_bottom - n_top)

    @staticmethod
    def _item_box(quad):
        """计算四边形的边界框"""
        x_cords = [p[0] for p in quad]
        y_cords = [p[1] for p in quad]
        return min(x_cords), min(y_cords), max(x_cords), max(y_cords)


def convert_bbox_format(bbox_points: List[List[int]]) -> List[int]:
    """将OCR的四点bbox格式转换为标准的[x1, y1, x2, y2]格式"""
    xs = [point[0] for point in bbox_points]
    ys = [point[1] for point in bbox_points]
    return [min(xs), min(ys), max(xs), max(ys)]


def calculate_center(bbox: List[int]) -> List[float]:
    """计算bbox的中心点坐标"""
    return [(bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2]


def calculate_center_y(bbox: List[int]) -> float:
    """计算bbox的垂直中心点坐标"""
    return (bbox[1] + bbox[3]) / 2


def calculate_distance(center1: List[float], center2: List[float]) -> float:
    """计算两个中心点之间的欧几里得距离"""
    return math.sqrt((center1[0] - center2[0]) ** 2 + (center1[1] - center2[1]) ** 2)


def calculate_overlap(bbox1: List[int], bbox2: List[int]) -> float:
    """计算两个bbox的重叠面积比例"""
    # 确定相交区域的坐标
    x1 = max(bbox1[0], bbox2[0])
    y1 = max(bbox1[1], bbox2[1])
    x2 = min(bbox1[2], bbox2[2])
    y2 = min(bbox1[3], bbox2[3])

    # 计算相交区域面积
    intersection_area = max(0, x2 - x1) * max(0, y2 - y1)

    # 计算两个bbox的面积
    bbox1_area = (bbox1[2] - bbox1[0]) * (bbox1[3] - bbox1[1])
    bbox2_area = (bbox2[2] - bbox2[0]) * (bbox2[3] - bbox2[1])

    # 计算重叠比例（相对于较小框的面积）
    min_area = min(bbox1_area, bbox2_area)
    if min_area == 0:
        return 0.0
    return intersection_area / min_area


def find_matching_ocr_items(result_item: Dict[str, Any], ocr_data: List[Dict[str, Any]],
                            overlap_threshold: float = 0.3, distance_threshold: float = 50) -> List[Dict[str, Any]]:
    """为result项找到匹配的OCR数据，使用重叠面积比例和中心点距离双重标准"""
    matching_ocr = []
    result_bbox = result_item["bbox"]
    result_page = result_item["page"]
    result_center = calculate_center(result_bbox)

    if result_bbox == [0, 0, 0, 0]:
        return [{
            "text": result_item.get("text", ""),
            "category": result_item.get("category", ""),
            "page": result_item.get("page", ""),
            "bbox": [[0, 0], [0, 0], [0, 0], [0, 0]],
        }]

    for ocr_item in ocr_data:
        # 确保页面相同
        if ocr_item["page"] != result_page:
            continue

        # 转换OCR bbox格式
        ocr_bbox = convert_bbox_format(ocr_item["bbox"])
        ocr_center = calculate_center(ocr_bbox)

        # 计算重叠比例
        overlap_ratio = calculate_overlap(result_bbox, ocr_bbox)

        # 计算中心点距离
        distance = calculate_distance(result_center, ocr_center)

        # 如果重叠比例超过阈值或中心点距离小于阈值，则认为匹配
        if overlap_ratio >= overlap_threshold or distance <= distance_threshold:
            matching_ocr.append(ocr_item)

    return matching_ocr


def add_ocr_to_result(data: Dict[str, Any]) -> Dict[str, Any]:
    """为result中的每项添加对应的OCR数据"""
    result = data.get("result", [])
    ocr_data = data.get("ocr", [])

    # 为每个result项添加匹配的OCR数据
    for item in result:
        matching_ocr = find_matching_ocr_items(item, ocr_data)
        item["ocr"] = matching_ocr

    return data


def group_ocr_by_lines(ocr_items: List[Dict[str, Any]]) -> List[List[Dict[str, Any]]]:
    """将OCR项按行分组，使用same_line方法判断是否在同一行"""
    if not ocr_items:
        return []

    # 转换bbox格式并计算每项的垂直中心
    for item in ocr_items:
        item["standard_bbox"] = convert_bbox_format(item["bbox"])
        item["center_y"] = calculate_center_y(item["standard_bbox"])

    # 按垂直中心排序
    sorted_items = sorted(ocr_items, key=lambda x: x["center_y"])

    # 按行分组
    lines = []
    current_line = [sorted_items[0]]

    for i in range(1, len(sorted_items)):
        # 使用same_line方法判断是否在同一行
        if CoordinateComparator.same_line(sorted_items[i]['bbox'], sorted_items[i - 1]['bbox']):
            current_line.append(sorted_items[i])
        else:
            # 按水平位置排序当前行
            current_line_sorted = sorted(current_line, key=lambda x: x["standard_bbox"][0])
            lines.append(current_line_sorted)
            current_line = [sorted_items[i]]

    # 添加最后一行
    if current_line:
        current_line_sorted = sorted(current_line, key=lambda x: x["standard_bbox"][0])
        lines.append(current_line_sorted)

    return lines


def process_ocr_text(item: Dict[str, Any]) -> List[Dict[str, Any]]:
    """处理result数据中的OCR结果，按行排序并重新组织文本"""
    item["old_text"] = item.get("text", '')
    item["old_ocr"] = item.get("ocr", [])

    # 如果有OCR数据，则处理
    if "old_ocr" in item and item["old_ocr"]:
        # 按行分组OCR项
        lines = group_ocr_by_lines(item["old_ocr"])

        # 构建新的文本
        new_text_lines = []
        # 构建新的ocr结果
        new_ocr = []
        for line in lines:
            line_text = "".join(ocr_item["text"] for ocr_item in line)
            new_text_lines.append(line_text)
            new_ocr.extend(line)

        # 更新文本
        item["text"] = "\n".join(new_text_lines)
        # 更新ocr结果
        item["ocr"] = new_ocr
    else:
        # 如果没有OCR数据，保持原样
        item["text"] = item["old_text"]

    return item


from math import sqrt



class Coordinate:
    def __init__(self, item):
        self.coordinate = item

    @staticmethod
    def y_dist_two_line(line1, line2):
        """ 计算两条线段之间的垂直距离 """
        # 获取line1的坐标
        x1 = line1[0][0]
        y1 = line1[0][1]
        x2 = line1[1][0]
        y2 = line1[1][1]

        # 获取line2的坐标
        x3 = line2[0][0]
        y3 = line2[0][1]
        x4 = line2[1][0]
        y4 = line2[1][1]

        # 如果line1的x坐标相同
        if x1 - x2 == 0:
            # 计算line2的中点
            point = ((x3 + x4) / 2, (y3 + y4) / 2)
            # 返回line2的中点与line1的y坐标的差值
            return point[1] - y1
        else:
            # 计算line2的中点
            point = ((x3 + x4) / 2, (y3 + y4) / 2)

            # 计算line1的斜率
            a = y2 - y1
            b = x1 - x2
            c = x2 * y1 - x1 * y2

            # 如果斜率为0
            if a == 0:
                # 如果中点的y坐标大于line1的y坐标，则返回1，否则返回-1
                ratio = 1 if point[1] >= y1 else -1
            else:
                # 调用Coordinate类的get_vertical_direction方法，计算中点与line1的垂直方向
                ratio = Coordinate.get_vertical_direction((a, b, c), point)
            # 计算中点与line1的距离
            dist = ratio * abs(int((a * point[0] + b * point[1] + c) / sqrt(pow(a, 2) + pow(b, 2))))

            # 返回距离
            return dist

    @staticmethod
    def x_dist_two_line(line1, line2):
        """计算两条线段之间的x轴距离"""
        x1 = line1[0][0]
        y1 = line1[0][1]
        x2 = line1[1][0]
        y2 = line1[1][1]

        x3 = line2[0][0]
        y3 = line2[0][1]
        x4 = line2[1][0]
        y4 = line2[1][1]

        if x1 - x2 == 0:
            point = ((x3 + x4) / 2, (y3 + y4) / 2)
            return point[0] - x1
        else:
            point = ((x3 + x4) / 2, (y3 + y4) / 2)

            a = y2 - y1
            b = x1 - x2
            c = x2 * y1 - x1 * y2

            ratio = Coordinate.get_horizon_direction((a, b, c), point)
            dist = ratio * abs(int((a * point[0] + b * point[1] + c) / sqrt(pow(a, 2) + pow(b, 2))))

            return dist

    def get_line(self, key):
        """ self """
        key_dict = {
            'top': (0, 1),
            'bottom': (3, 2),
            'left': (0, 3),
            'right': (1, 2)
        }
        i, j = key_dict[key]
        return [self.coordinate[i], self.coordinate[j]]

    def get_overlap(self, coordinate2):
        """计算两个坐标对象之间的垂直重叠距离"""

        dist1 = self.y_dist_two_line(self.get_line('top'), coordinate2.get_line('top'))
        dist2 = self.y_dist_two_line(self.get_line('bottom'), coordinate2.get_line('bottom'))

        line1 = self.get_line('top') if dist1 <= 0 else coordinate2.get_line('top')
        line2 = self.get_line('bottom') if dist2 >= 0 else coordinate2.get_line('bottom')

        return self.y_dist_two_line(line1, line2)

    def get_overlap_horizon(self, coordinate2):
        """计算两个坐标对象之间的水平重叠距离"""

        dist1 = self.x_dist_two_line(self.get_line('left'), coordinate2.get_line('left'))
        dist2 = self.x_dist_two_line(self.get_line('right'), coordinate2.get_line('right'))

        line1 = self.get_line('left') if dist1 <= 0 else coordinate2.get_line('left')
        line2 = self.get_line('right') if dist2 >= 0 else coordinate2.get_line('right')

        return self.x_dist_two_line(line1, line2)

    @staticmethod
    def get_vertical_direction(linear, point):
        """ 计算点与线段的垂直方向 """
        a, b, c = linear
        k1 = -1.0 * a / b
        k2 = -1.0 / k1
        b2 = point[1] - k2 * point[0]
        # get crossover point
        x = -1 * (b * b2 + c) / (a + b * k2)
        y = k2 * x + b2

        return 1 if point[1] >= y else -1

    @staticmethod
    def get_horizon_direction(linear, point):
        """ 计算点与线段的水平方向 """
        a, b, c = linear
        x, y = point
        # 处理垂直线情况(b=0)
        if b == 0:
            # 直线方程为ax + c = 0 → x = -c/a
            line_x = -c / a
            return 1 if x >= line_x else -1

        # 处理水平线情况(a=0)
        if a == 0:
            # 直线方程为by + c = 0 → y = -c/b
            line_y = -c / b
            return 1 if y >= line_y else -1  # 或者根据需求调整水平线的左右定义
        k1 = -1.0 * a / b
        k2 = -1.0 / k1
        b2 = point[1] - k2 * point[0]
        # get crossover point
        x = -1 * (b * b2 + c) / (a + b * k2)

        return 1 if point[0] >= x else -1

def cross_point(quad1, quad2):
    """计算两条直线的交点"""
    # 解包坐标点
    (x1, y1), (x2, y2) = quad1[0], quad1[1]
    (x3, y3), (x4, y4) = quad2[0], quad2[1]

    # 计算两条线的增量
    dx1, dy1 = x2 - x1, y2 - y1
    dx2, dy2 = x4 - x3, y4 - y3

    # 检查垂直线情况
    is_vert1 = dx1 == 0
    is_vert2 = dx2 == 0

    if is_vert1 and is_vert2:
        return None  # 两条都是垂直线，无交点

    if is_vert1:
        # 第一条垂直，第二条不垂直
        k2 = dy2 / dx2
        b2 = y3 - k2 * x3
        x = x1
        y = k2 * x + b2
        return [int(x), int(y)]

    if is_vert2:
        # 第二条垂直，第一条不垂直
        k1 = dy1 / dx1
        b1 = y1 - k1 * x1
        x = x3
        y = k1 * x + b1
        return [int(x), int(y)]

    # 两条线都不垂直
    k1 = dy1 / dx1
    k2 = dy2 / dx2

    # 检查平行线
    if abs(k1 - k2) < 1e-10:  # 浮点数容差
        return None

    # 计算截距
    b1 = y1 - k1 * x1
    b2 = y3 - k2 * x3

    # 计算交点
    x = (b2 - b1) / (k1 - k2)
    y = k1 * x + b1

    return [int(x), int(y)]