
import sys

from loguru import logger


def get_log_path(log):
    import os
    import sys
    """获取程序所在目录（打包后为exe所在目录）"""
    if getattr(sys, 'frozen', False):  # 判断是否打包
        base_path = os.path.dirname(sys.executable)  # 打包后返回exe所在目录
    else:
        base_path = os.path.dirname(os.path.abspath(__file__))  # 开发环境返回脚本目录
    return os.path.join(base_path, 'logs/{}'.format(log))

def get_config_path():
    import os
    import sys
    """获取程序所在目录（打包后为exe所在目录）"""
    if getattr(sys, 'frozen', False):  # 判断是否打包
        base_path = os.path.dirname(sys.executable)  # 打包后返回exe所在目录
    else:
        base_path = os.path.dirname(os.path.abspath(__file__))  # 开发环境返回脚本目录
    return os.path.join(base_path, 'app_config.yaml')

config_path = get_config_path()

# 然后用 config_path 读取配置
import yaml
with open(config_path, 'r', encoding='utf-8') as f:
    app_config = yaml.safe_load(f)


def init_logger():
    """初始化日志配置"""
    # 清除默认的日志输出
    logger.remove()

    # 配置控制台日志输出
    logger.add(
        sys.stdout,
        level="INFO",  # 控制台日志级别
        format="<cyan>{time:YYYY-MM-DD HH:mm:ss.SSS}</cyan> | "
               "<level>{level:<8}</level> | "
               "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
               "{message}",
        colorize=True,
        backtrace=True,  # 错误堆栈信息
        diagnose=True,  # 异常诊断信息
    )

    # 可选：将日志输出到主日志文件
    logger.add(get_log_path("info.log"),
               level="INFO",  # 记录所有日志（INFO及以上）
               rotation="1 week",  # 按照周进行日志文件滚动
               retention=app_config['info']['save_days'],  # 保留最近30天的日志文件 "30 days"
               compression="zip",  # 日志文件压缩存档
               format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level:<8} | {name}:{function}:{line} | {message}",
               backtrace=True,  # 错误堆栈信息
               diagnose=True)  # 异常诊断信息

    # 可选：记录异常日志（带堆栈跟踪）到单独的文件
    logger.add(get_log_path("error.log"),
               level="ERROR",  # 仅记录错误级别及以上的日志
               rotation="1 week",  # 当文件大小超过1MB时进行滚动
               retention=app_config['info']['save_days'],  # 保留最近7天的异常日志 "30 days"
               compression="zip",  # 错误日志文件压缩存档
               format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level:<8} | {name}:{function}:{line} | {message}")


# 初始化日志
init_logger()
