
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
    config = yaml.safe_load(f)


# def start_grpc_server():
#     """启动gRPC服务器"""
#     from grpc_server import serve
#     print("Starting gRPC server...")
#     serve()


def start_flask_server():
    """启动Flask服务器"""
    from flask_server import serve
    print("Starting Flask server...")
    serve()


if __name__ == '__main__':
    # 根据配置选择启动的服务
    if config['env'].lower() == 'grpc':
        # start_grpc_server()
        print("gRPC server is not implemented yet.")
    elif config['env'].lower() == 'flask':
        start_flask_server()
    else:
        raise ValueError(f"Invalid APP_SERVER value: {config['env']}. "
                         "Must be 'grpc' or 'flask'.")