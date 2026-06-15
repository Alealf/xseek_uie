#!/bin/bash

# 激活conda环境
source /opt/conda/etc/profile.d/conda.sh
conda activate zhihua
# 打印Python
python -V
# 执行主应用程序
python app.py
#service ssh start
#tail -f /dev/null