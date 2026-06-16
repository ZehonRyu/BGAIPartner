"""
项目配置文件
所有业务与模型参数统一在此管理
"""
import os
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# === 服务配置 ===
APP_HOST = os.getenv("APP_HOST", "0.0.0.0")
APP_PORT = int(os.getenv("APP_PORT", 8000))
CUDA_DEVICE = int(os.getenv("CUDA_DEVICE", 0))

# === API安全配置 ===
API_TOKEN = os.getenv("API_TOKEN", "")

# === 日志配置 ===
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
LOG_FILE = os.getenv("LOG_FILE", "app.log")

# === 模型运行模式 ===
MODEL_MODE = os.getenv("MODEL_MODE", "api")  # local: 本地模型, api: 在线API

# === 在线多模态API配置 ===
MULTIMODAL_API_KEY = os.getenv("MULTIMODAL_API_KEY", "")
MULTIMODAL_API_URL = os.getenv("MULTIMODAL_API_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions")
MULTIMODAL_MODEL_NAME = os.getenv("MULTIMODAL_MODEL_NAME", "qwen-vl-plus")

# === 本地模型配置（MODEL_MODE=local时使用）===
BASE_MODEL_PATH = os.getenv("BASE_MODEL_PATH", "./models/Qwen-VL-4B-Chat-Int4")
LORA_PATH_BEGINNER = os.getenv("LORA_PATH_BEGINNER", "./lora/beginner")
LORA_PATH_HARDCORE = os.getenv("LORA_PATH_HARDCORE", "./lora/hardcore")
LORA_PATH_CASUAL = os.getenv("LORA_PATH_CASUAL", "./lora/casual")

# 量化参数
LOAD_IN_4BIT = True
LOAD_IN_8BIT = False
BITS_AND_BYTES_CONFIG = {
    "load_in_4bit": True,
    "bnb_4bit_use_double_quant": True,
    "bnb_4bit_quant_type": "nf4",
    "bnb_4bit_compute_dtype": "float16"
}

# LoRA配置
LORA_R = 8
LORA_ALPHA = 16
LORA_DROPOUT = 0.05
LORA_TARGET_MODULES = ["q_proj", "v_proj"]

# 推理参数
MAX_NEW_TOKENS = 512
TEMPERATURE = 0.7
TOP_P = 0.9
REPETITION_PENALTY = 1.05

# === RAG配置 ===
VECTOR_DB_PATH = os.getenv("VECTOR_DB_PATH", "./vector_db")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")

# RAG检索参数
RAG_TOP_K = 3
RAG_CHUNK_SIZE = 512
RAG_CHUNK_OVERLAP = 64
RAG_SEARCH_TYPE = "similarity"

# === 图片限制配置 ===
MAX_IMAGE_SIZE = int(os.getenv("MAX_IMAGE_SIZE", 5 * 1024 * 1024))  # 5MB
ALLOWED_IMAGE_EXTENSIONS = os.getenv("ALLOWED_IMAGE_EXTENSIONS", "jpg,jpeg,png,gif").split(",")
IMAGE_WIDTH_LIMIT = int(os.getenv("IMAGE_WIDTH_LIMIT", 2048))
IMAGE_HEIGHT_LIMIT = int(os.getenv("IMAGE_HEIGHT_LIMIT", 2048))

# === 超时配置 ===
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", 60))
MODEL_LOAD_TIMEOUT = int(os.getenv("MODEL_LOAD_TIMEOUT", 300))

# === 语气类型定义 ===
class ToneType:
    BEGINNER = "beginner"    # 萌新教学
    HARDCORE = "hardcore"    # 硬核裁判
    CASUAL = "casual"        # 休闲娱乐

    @classmethod
    def all(cls):
        return [cls.BEGINNER, cls.HARDCORE, cls.CASUAL]

    @classmethod
    def get_lora_path(cls, tone):
        path_map = {
            cls.BEGINNER: LORA_PATH_BEGINNER,
            cls.HARDCORE: LORA_PATH_HARDCORE,
            cls.CASUAL: LORA_PATH_CASUAL
        }
        return path_map.get(tone, LORA_PATH_CASUAL)

    @classmethod
    def get_tone_description(cls, tone):
        desc_map = {
            cls.BEGINNER: "萌新教学 - 通俗易懂的讲解风格",
            cls.HARDCORE: "硬核裁判 - 专业严谨的规则解读",
            cls.CASUAL: "休闲娱乐 - 轻松活泼的聊天风格"
        }
        return desc_map.get(tone, "未知语气")

# === CORS配置 ===
CORS_ORIGINS = [
    "*"  # 允许所有来源，生产环境应限制具体域名
]

# === 请求日志配置 ===
REQUEST_LOG_FORMAT = "{time} | {level} | {client_ip} | {method} | {path} | {status_code} | {response_time}"