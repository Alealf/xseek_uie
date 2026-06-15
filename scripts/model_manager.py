import os
import sys
import threading
import time
import yaml
from logger_setup import logger
from transformers import AutoModelForCausalLM, AutoTokenizer, GenerationConfig


def get_config_path():
    """智能获取配置文件路径"""
    base_dir = os.path.dirname(sys.executable if getattr(sys, 'frozen', False)
                               else os.path.abspath(__file__))
    candidate_paths = [
        os.path.join(os.path.dirname(base_dir), 'app_config.yaml'),
        os.path.join(base_dir, 'app_config.yaml')
    ]
    for path in candidate_paths:
        if os.path.isfile(path):
            return path
    raise FileNotFoundError("找不到配置文件: app_config.yaml")


# 加载配置（增加健壮性检查）
try:
    config_path = get_config_path()
    with open(config_path, 'r', encoding='utf-8') as f:
        app_config = yaml.safe_load(f)
    # 检查必要配置项
    if 'model_config' not in app_config:
        raise ValueError("配置文件中缺少 'model_config' 键")
except FileNotFoundError as e:
    logger.error(f"错误: {e}")
    sys.exit(1)
except (yaml.YAMLError, ValueError) as e:
    logger.error(f"配置文件错误: {e}")
    sys.exit(1)


class ModelManager:
    """模型管理器（单例模式）"""
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(ModelManager, cls).__new__(cls)
                cls._instance._initialized = False
            return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self.models = {}
        self.tokenizers = {}
        self.generation_configs = {}
        self.model_configs = {}
        self._initialized = True

    def register_models(self, config_dict):
        """注册模型配置"""
        for model_name, config in config_dict.items():
            if model_name in self.model_configs:
                logger.info(f"模型 {model_name} 已注册，跳过")
                continue
            self.model_configs[model_name] = config
            logger.info(f"已注册模型: {model_name}")

    def preload_registered_models(self, use_flash_attention=False, dtype="float32"):
        """预加载所有注册模型"""
        for model_name, config in self.model_configs.items():
            model_id = config["model_id"]
            model_dtype = config.get("dtype", dtype)
            self.preload_model(model_id, use_flash_attention, model_dtype)

    def preload_model(self, model_id, use_flash_attention=False, dtype="float32"):
        """预加载单个模型（自动分配设备）"""
        if model_id in self.models:
            logger.info(f"模型 {model_id} 已加载，跳过")
            return
        logger.info(f"加载模型: {model_id}")
        start_time = time.time()
        try:
            # 自动分配到 GPU/CPU
            model = AutoModelForCausalLM.from_pretrained(
                model_id,
                dtype=dtype,
                device_map="auto",  # 关键优化：自动使用 GPU
                trust_remote_code=True  # 支持自定义模型
            )
            model.eval()

            tokenizer = AutoTokenizer.from_pretrained(
                model_id,
                padding_side="left",
                trust_remote_code=True
            )
            if tokenizer.pad_token_id is None:
                tokenizer.pad_token_id = tokenizer.eos_token_id
            tokenizer.return_offsets_mapping = True  # 统一开启偏移量映射

            generation_config = GenerationConfig.from_pretrained(model_id)

            self.models[model_id] = model
            self.tokenizers[model_id] = tokenizer
            self.generation_configs[model_id] = generation_config

            logger.info(f"模型 {model_id} 加载完成，耗时: {time.time() - start_time:.2f}秒")
        except Exception as e:
            logger.error(f"加载模型 {model_id} 失败: {str(e)}")

    def unload_model(self, model_id):
        """卸载模型释放资源（新增）"""
        if model_id in self.models:
            del self.models[model_id]
            del self.tokenizers[model_id]
            del self.generation_configs[model_id]
            logger.info(f"模型 {model_id} 已卸载")
        else:
            logger.warning(f"模型 {model_id} 未加载，无需卸载")

    def get_model(self, model_id):
        if model_id not in self.models:
            raise ValueError(f"模型 {model_id} 未加载，请先预加载")
        return self.models[model_id]

    def get_tokenizer(self, model_id):
        if model_id not in self.tokenizers:
            raise ValueError(f"分词器 {model_id} 未加载")
        return self.tokenizers[model_id]

    def get_generation_config(self, model_id):
        if model_id not in self.generation_configs:
            raise ValueError(f"生成配置 {model_id} 未加载")
        return self.generation_configs[model_id]


# 初始化模型管理器
model_manager = ModelManager()
model_manager.register_models(app_config['model_config'])
model_manager.preload_registered_models()
