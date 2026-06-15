## CPU paddle 安装和推理
### 1. 安装
```shell
python -m pip install paddlepaddle==3.1.1 -i https://www.paddlepaddle.org.cn/packages/stable/cpu/
pip install --pre --upgrade paddlenlp==3.0.0b3.post20250222 -f https://www.paddlepaddle.org.cn/whl/paddlenlp.html  -i https://pypi.mirrors.ustc.edu.cn/simple/
pip install --upgrade h11 -i https://pypi.mirrors.ustc.edu.cn/simple/ 
pip uninstall aistudio-sdk
pip install aistudio-sdk==0.2.6 -i https://pypi.mirrors.ustc.edu.cn/simple/
sudo apt-get update
sudo apt-get install numactl
```
#### 修改源代码，可有起始与结束位置
```python
if self._predictor_type == "paddle-inference":
    if use_pir_api():
        self._config = paddle.inference.Config(self._static_model_file, self._static_params_file)
    else:
        self._config = paddle.inference.Config(self._static_model_file, self._static_params_file)
```         

### qwen3-4b-instruct-2507参数设置
##  测试样本,车辆合格证:49_0020.jpg
# 默认batch_size: 响应时间: 55.06s  54.677s  53.573s 53.669s
# batch_size: 512  ubatch_size 512  响应时间:  55.008s 53.618s 53.692s
# batch_size: 1024  ubatch_size 512  响应时间: 54.755s

# 修改max_tokens=128, 响应时间: 5.65s 5.442s 6.82s 5.477s  输出有限
# 修改max_tokens=1280, 响应时间: 42.744s 42.669s

# 修改temp=0.7 top-k=20 top-p=0.8 min-p=0
# 修改temp=0.3 top-k=20 top-p=0.7 min-p=0

