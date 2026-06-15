# 使用 modelscope 官方 GPU 镜像作为基础镜像
FROM modelscope-registry.cn-hangzhou.cr.aliyuncs.com/modelscope-repo/modelscope:ubuntu22.04-cuda12.1.0-py311-torch2.3.1-tf2.16.1-1.29.0

# 设置非交互模式和时区
ENV DEBIAN_FRONTEND=noninteractive TZ=Asia/Shanghai

# 更换 apt 源为阿里云镜像以提升下载速度
RUN cp /etc/apt/sources.list /etc/apt/sources.list.bak && \
    echo "deb http://mirrors.aliyun.com/ubuntu/ jammy main restricted universe multiverse" > /etc/apt/sources.list && \
    echo "deb http://mirrors.aliyun.com/ubuntu/ jammy-security main restricted universe multiverse" >> /etc/apt/sources.list && \
    echo "deb http://mirrors.aliyun.com/ubuntu/ jammy-updates main restricted universe multiverse" >> /etc/apt/sources.list

# 安装系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    wget \
    vim \
    openssh-server \
    tzdata \
    && rm -rf /var/lib/apt/lists/*

# 设置工作目录
WORKDIR /app

# 复制依赖文件
COPY requirements.txt /app

RUN pip install --upgrade pip setuptools -i https://pypi.mirrors.ustc.edu.cn/simple
# 安装指定版本的 paddlenlp 和其他依赖

RUN pip install --no-cache-dir --ignore-installed -r /app/requirements.txt -i https://pypi.mirrors.ustc.edu.cn/simple/ --timeout 7200

# 配置 SSH 服务（可选，根据你的需求保留或移除）
RUN mkdir /var/run/sshd && \
    echo 'root:zhihuacd2024' | chpasswd && \
    echo 'PermitRootLogin yes' >> /etc/ssh/sshd_config && \
    echo 'PasswordAuthentication yes' >> /etc/ssh/sshd_config

# 默认启动命令，激活环境并运行 Python 版本，同时启动 SSH 服务
CMD ["/bin/bash", "-ic", "python -V && service ssh start && bash"]

# docker build -t zhihua/xseek_uie:1111 -f Dockerfile .
# docker save -o xseek_uie_1111.tar zhihua/xseek_uie:1111
# docker load -i xseek_uie_1111.tar