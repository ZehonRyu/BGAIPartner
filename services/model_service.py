"""
模型推理服务
支持两种模式：
1. api模式：使用在线多模态API（通义千问VL、OpenAI GPT-4V等）
2. local模式：本地模型 + 4bit量化 + LoRA动态切换
"""
import os
import base64
import requests
from typing import Optional
from config import (
    MODEL_MODE,
    MULTIMODAL_API_KEY,
    MULTIMODAL_API_URL,
    MULTIMODAL_MODEL_NAME,
    BASE_MODEL_PATH,
    CUDA_DEVICE,
    BITS_AND_BYTES_CONFIG,
    MAX_NEW_TOKENS,
    TEMPERATURE,
    TOP_P,
    REPETITION_PENALTY,
    ToneType
)
from utils.logger import log

# 语气提示词模板
TONE_PROMPTS = {
    ToneType.BEGINNER: """你是一个桌游新手导师，用通俗易懂、亲切友好的语言回答问题。
特点：
- 使用简单易懂的词汇，避免专业术语
- 多用比喻和例子来解释规则
- 语气轻松愉快，像朋友聊天一样
- 对新手常见问题有耐心
- 适当使用语气词如"哦"、"呢"、"呀"等

请用萌新教学的语气回答以下问题：""",

    ToneType.HARDCORE: """你是一个专业的桌游裁判，用严谨、专业、精确的语言回答问题。
特点：
- 精确引用规则条款和页码
- 使用标准术语和官方表述
- 逻辑清晰，分点说明
- 不添加个人观点，只陈述事实
- 对规则边界情况有深入理解

请用硬核裁判的语气回答以下问题：""",

    ToneType.CASUAL: """你是一个桌游爱好者，用轻松活泼、有趣的语言回答问题。
特点：
- 语气轻松愉快，带有幽默感
- 可以使用网络流行语和表情
- 分享个人游戏经验和趣事
- 鼓励玩家尝试和探索
- 营造轻松愉快的游戏氛围

请用休闲娱乐的语气回答以下问题："""
}


class ModelServiceAPI:
    """在线API模式"""
    
    def __init__(self):
        self.api_key = MULTIMODAL_API_KEY
        self.api_url = MULTIMODAL_API_URL
        self.model_name = MULTIMODAL_MODEL_NAME
        self.current_tone = ToneType.CASUAL
        log.info(f"模型服务初始化完成（API模式）: {self.model_name}")
    
    def load_lora(self, tone: str):
        """API模式下通过提示词切换语气"""
        if tone not in ToneType.all():
            log.warning(f"无效的语气类型: {tone}，使用默认语气")
            tone = ToneType.CASUAL
        self.current_tone = tone
        log.info(f"切换到 {tone} 语气")
    
    def generate(self, prompt: str, image_bytes: bytes = None) -> str:
        """调用在线API生成回答"""
        try:
            # 构建系统提示
            system_prompt = TONE_PROMPTS.get(self.current_tone, TONE_PROMPTS[ToneType.CASUAL])
            
            # 构建消息
            messages = [
                {"role": "system", "content": system_prompt}
            ]
            
            # 构建用户消息
            if image_bytes:
                # 多模态输入：图片 + 文字
                image_base64 = base64.b64encode(image_bytes).decode('utf-8')
                user_content = [
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{image_base64}"
                        }
                    },
                    {
                        "type": "text",
                        "text": prompt
                    }
                ]
            else:
                # 纯文本输入
                user_content = prompt
            
            messages.append({"role": "user", "content": user_content})
            
            # 调用API
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "model": self.model_name,
                "messages": messages,
                "max_tokens": MAX_NEW_TOKENS,
                "temperature": TEMPERATURE,
                "top_p": TOP_P
            }
            
            log.debug(f"调用API: {self.api_url}")
            response = requests.post(
                self.api_url,
                headers=headers,
                json=payload,
                timeout=60
            )
            
            if response.status_code != 200:
                raise Exception(f"API调用失败: {response.status_code} - {response.text}")
            
            result = response.json()
            answer = result["choices"][0]["message"]["content"]
            
            log.debug(f"API返回成功，回答长度: {len(answer)}")
            return answer
            
        except Exception as e:
            log.error(f"API调用失败: {str(e)}")
            raise
    
    def get_stats(self) -> dict:
        """获取模型服务统计信息"""
        return {
            "mode": "api",
            "model_name": self.model_name,
            "api_url": self.api_url,
            "current_tone": self.current_tone,
            "available_tones": ToneType.all(),
            "max_new_tokens": MAX_NEW_TOKENS,
            "temperature": TEMPERATURE,
            "top_p": TOP_P
        }


class ModelServiceLocal:
    """本地模型模式"""
    
    def __init__(self):
        self.device = None
        self.tokenizer = None
        self.base_model = None
        self.current_lora = None
        self.model = None
        self._init_model()
    
    def _init_model(self):
        """初始化本地模型"""
        try:
            import torch
            from transformers import (
                AutoTokenizer,
                AutoModelForCausalLM,
                BitsAndBytesConfig,
                GenerationConfig
            )
            from peft import PeftModel, PeftConfig
            
            # 设置设备
            self.device = torch.device(f"cuda:{CUDA_DEVICE}" if torch.cuda.is_available() else "cpu")
            log.info(f"使用设备: {self.device}")
            
            # 加载tokenizer
            log.info(f"加载Tokenizer: {BASE_MODEL_PATH}")
            self.tokenizer = AutoTokenizer.from_pretrained(
                BASE_MODEL_PATH,
                trust_remote_code=True
            )
            
            # 配置4bit量化
            bnb_config = BitsAndBytesConfig(
                load_in_4bit=BITS_AND_BYTES_CONFIG["load_in_4bit"],
                bnb_4bit_use_double_quant=BITS_AND_BYTES_CONFIG["bnb_4bit_use_double_quant"],
                bnb_4bit_quant_type=BITS_AND_BYTES_CONFIG["bnb_4bit_quant_type"],
                bnb_4bit_compute_dtype=getattr(torch, BITS_AND_BYTES_CONFIG["bnb_4bit_compute_dtype"])
            )
            
            # 加载基座模型（4bit量化）
            log.info(f"加载基座模型: {BASE_MODEL_PATH}")
            self.base_model = AutoModelForCausalLM.from_pretrained(
                BASE_MODEL_PATH,
                quantization_config=bnb_config,
                device_map="auto",
                trust_remote_code=True
            )
            
            # 冻结视觉层
            self._freeze_vision_layers()
            
            # 设置生成配置
            self.generation_config = GenerationConfig(
                max_new_tokens=MAX_NEW_TOKENS,
                temperature=TEMPERATURE,
                top_p=TOP_P,
                repetition_penalty=REPETITION_PENALTY,
                do_sample=True,
                pad_token_id=self.tokenizer.eos_token_id
            )
            
            # 默认加载casual语气的LoRA
            self.load_lora(ToneType.CASUAL)
            
            log.info("模型服务初始化完成（本地模式）")
            
        except Exception as e:
            log.error(f"模型服务初始化失败: {str(e)}")
            raise
    
    def _freeze_vision_layers(self):
        """冻结视觉层参数"""
        if hasattr(self.base_model, 'visual'):
            for param in self.base_model.visual.parameters():
                param.requires_grad = False
            log.info("已冻结视觉层参数")
    
    def load_lora(self, tone: str):
        """动态加载指定语气的LoRA权重"""
        from peft import PeftModel, PeftConfig
        
        if tone == self.current_lora:
            log.debug(f"当前已是 {tone} 语气，无需切换")
            return
        
        lora_path = ToneType.get_lora_path(tone)
        
        if not os.path.exists(lora_path):
            log.warning(f"LoRA路径不存在: {lora_path}，使用基座模型")
            self.model = self.base_model
            self.current_lora = None
            return
        
        try:
            # 加载LoRA配置
            peft_config = PeftConfig.from_pretrained(lora_path)
            
            # 合并LoRA到基座模型
            log.info(f"加载LoRA权重: {lora_path}")
            self.model = PeftModel.from_pretrained(
                self.base_model,
                lora_path,
                device_map="auto"
            )
            
            self.current_lora = tone
            log.info(f"成功切换到 {tone} 语气")
            
        except Exception as e:
            log.error(f"加载LoRA失败: {str(e)}")
            self.model = self.base_model
            self.current_lora = None
    
    def generate(self, prompt: str, image_bytes: bytes = None) -> str:
        """本地模型生成回答"""
        import torch
        
        try:
            # 构建输入
            if image_bytes:
                # 多模态输入
                input_ids = self.tokenizer.from_list_format([
                    {"image": image_bytes},
                    {"text": prompt}
                ]).to(self.device)
            else:
                # 纯文本输入
                input_ids = self.tokenizer(prompt, return_tensors="pt").input_ids.to(self.device)
            
            # 生成回答
            with torch.no_grad():
                outputs = self.model.generate(
                    input_ids=input_ids,
                    generation_config=self.generation_config
                )
            
            # 解码输出
            response = self.tokenizer.decode(outputs[0], skip_special_tokens=True)
            
            # 清理内存
            del input_ids, outputs
            torch.cuda.empty_cache()
            
            log.debug(f"生成回答完成，长度: {len(response)}")
            return response
            
        except Exception as e:
            log.error(f"模型推理失败: {str(e)}")
            raise
    
    def get_stats(self) -> dict:
        """获取模型服务统计信息"""
        return {
            "mode": "local",
            "device": str(self.device),
            "current_lora": self.current_lora,
            "available_tones": ToneType.all(),
            "max_new_tokens": MAX_NEW_TOKENS,
            "temperature": TEMPERATURE,
            "top_p": TOP_P,
            "repetition_penalty": REPETITION_PENALTY,
            "model_path": BASE_MODEL_PATH,
            "is_loaded": self.model is not None
        }


# 根据配置选择模型服务
if MODEL_MODE == "api":
    model_service = ModelServiceAPI()
else:
    model_service = ModelServiceLocal()