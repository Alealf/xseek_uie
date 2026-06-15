from minio import Minio
from minio.error import S3Error
from logger_setup import logger
import os

# 配置MinIO服务器信息 - 请替换为你的实际信息
MINIO_BUCKET_NAME = 'gdie'  # 存储桶名称
MINIO_ENDPOINT = '127.0.0.1:9000'  # MinIO服务器地址和端口
MINIO_ACCESS_KEY = 'zhihua'  # 访问密钥
MINIO_SECRET_KEY = 'zhihuacd2024'  # 秘密密钥
MINIO_SECURE = False  # 如果使用HTTPS则为True，否则为False


# 初始化MinIO客户端
def get_minio_client():
    """创建并返回MinIO客户端实例"""
    try:
        client = Minio(
            MINIO_ENDPOINT,
            access_key=MINIO_ACCESS_KEY,
            secret_key=MINIO_SECRET_KEY,
            secure=MINIO_SECURE
        )
        logger.info("MinIO客户端初始化成功")
        return client
    except Exception as e:
        logger.info(f"MinIO客户端初始化失败: {e}")
        return None


# 上传文件到MinIO
def upload_file_to_minio(client, bucket_name, object_name, file_path):
    """
    上传文件到MinIO服务器
    :param client: MinIO客户端实例
    :param bucket_name: 存储桶名称
    :param object_name: 在MinIO中存储的对象名称
    :param file_path: 要上传的本地文件路径
    """
    try:
        # 检查存储桶是否存在，如果不存在则创建
        if not client.bucket_exists(bucket_name):
            client.make_bucket(bucket_name)
            logger.info(f"存储桶 '{bucket_name}' 创建成功")

        # 上传文件
        client.fput_object(
            bucket_name,
            object_name,
            file_path
        )
        logger.info(f"文件 '{file_path}' 已成功上传为 '{object_name}'")
        return True
    except S3Error as e:
        logger.info(f"上传文件时发生错误: {e}")
        return False


# 从MinIO下载文件
def download_file_from_minio(client, bucket_name, object_name, file_path):
    """
    从MinIO服务器下载文件
    :param client: MinIO客户端实例
    :param bucket_name: 存储桶名称
    :param object_name: MinIO上的文件夹路径（不包含存储桶名）
    :param file_path: 本地下载目录路径
    """
    try:
        # 检查存储桶是否存在
        if not client.bucket_exists(bucket_name):
            print(f"存储桶 '{bucket_name}' 不存在")
            return False

        # 确保本地下载目录存在
        os.makedirs(file_path, exist_ok=True)

        # 列出文件夹中的所有对象（递归获取）
        objects = client.list_objects(
            bucket_name,
            prefix=object_name,
            recursive=True
        )
        downloaded_count = 0

        for obj in objects:
            # 获取相对路径（相对于指定的文件夹路径）
            if obj.object_name.startswith(object_name):
                relative_path = obj.object_name[len(object_name)+1:]

                # 构建本地文件路径
                local_file_path = os.path.join(file_path, relative_path)

                # 下载文件
                logger.info(f"正在下载: {obj.object_name} -> {local_file_path}")
                client.fget_object(
                    bucket_name,
                    obj.object_name,
                    local_file_path
                )
                downloaded_count += 1

        logger.info(f"下载完成！共下载 {downloaded_count} 个文件")
        return True
    except S3Error as e:
        logger.info(f"下载文件时发生错误: {e}")
        return False

def check_bucket_exists(client, bucket_name):
    """检查存储桶是否存在"""
    return client.bucket_exists(bucket_name)

minio_client = get_minio_client()

# 使用示例
if __name__ == "__main__":
    # 初始化客户端
    if minio_client is None:
        exit(1)

    # 设置参数

    file_dir = '1628637e'
    download_success = download_file_from_minio(
        minio_client,
        MINIO_BUCKET_NAME,
        f'{file_dir}',
        f'../raw_results/{file_dir}'
    )

    # 清理临时文件
    # if os.path.exists(upload_file_path):
    #     os.remove(upload_file_path)
    # if os.path.exists(download_file_path):
    #     os.remove(download_file_path)