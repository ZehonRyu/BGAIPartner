"""
API路由模块
"""
from fastapi import APIRouter, HTTPException, UploadFile, File, Query, Body, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional
from services.rag_service import rag_service
from services.model_service import model_service
from utils.logger import log, log_request
from utils.image_validator import ImageValidator
from utils.security import Security
from config import ToneType, REQUEST_TIMEOUT

router = APIRouter()

class TextQueryRequest(BaseModel):
    question: str
    tone: Optional[str] = ToneType.CASUAL

class TextQueryResponse(BaseModel):
    success: bool
    answer: str
    tone: str
    rag_context: str

class ImageQueryResponse(BaseModel):
    success: bool
    answer: str
    tone: str
    rag_context: str
    image_info: dict

class StatusResponse(BaseModel):
    success: bool
    model_status: dict
    rag_status: dict
    system_info: dict

@router.post("/api/text_query", response_model=TextQueryResponse, summary="文字问答")
async def text_query(request: Request, query: TextQueryRequest = Body(...)):
    """
    纯文字问答接口
    
    Args:
        question: 用户问题
        tone: 语气类型 (beginner/萌新教学, hardcore/硬核裁判, casual/休闲娱乐)
    
    Returns:
        回答内容及相关信息
    """
    try:
        # 验证Token
        await Security.verify_token(request)
        
        # 验证参数
        if not query.question.strip():
            raise HTTPException(status_code=400, detail="问题不能为空")
        
        if query.tone not in ToneType.all():
            raise HTTPException(status_code=400, detail=f"无效的语气类型，可选: {ToneType.all()}")
        
        # 记录请求
        log.info(f"文字问答请求: {query.question[:50]}... | 语气: {query.tone}")
        
        # RAG检索
        rag_context = rag_service.build_prompt_context(query.question)
        
        # 构建prompt
        if rag_context:
            prompt = f"{rag_context}\n\n问题: {query.question}\n请根据参考规则回答问题。"
        else:
            prompt = f"问题: {query.question}"
        
        # 加载对应语气的LoRA
        model_service.load_lora(query.tone)
        
        # 模型推理
        answer = model_service.generate(prompt)
        
        # 记录响应
        log.info(f"文字问答完成: {answer[:50]}...")
        
        return JSONResponse(content={
            "success": True,
            "answer": answer,
            "tone": query.tone,
            "rag_context": rag_context
        })
    
    except HTTPException as e:
        log.error(f"文字问答错误: {e.detail}")
        raise
    except Exception as e:
        log.error(f"文字问答异常: {str(e)}")
        raise HTTPException(status_code=500, detail=f"服务器内部错误: {str(e)}")

@router.post("/api/image_query", response_model=ImageQueryResponse, summary="图片+文字识图问答")
async def image_query(
    request: Request,
    image: UploadFile = File(...),
    question: str = Query(None),
    tone: str = Query(ToneType.CASUAL)
):
    """
    图片+文字识图问答接口
    
    Args:
        image: 上传的图片文件
        question: 用户问题（可选）
        tone: 语气类型 (beginner/萌新教学, hardcore/硬核裁判, casual/休闲娱乐)
    
    Returns:
        回答内容及相关信息
    """
    try:
        # 验证Token
        await Security.verify_token(request)
        
        # 验证参数
        if tone not in ToneType.all():
            raise HTTPException(status_code=400, detail=f"无效的语气类型，可选: {ToneType.all()}")
        
        # 读取图片
        image_bytes = await image.read()
        
        # 校验图片
        valid, msg = ImageValidator.validate_image(image_bytes, image.filename)
        if not valid:
            raise HTTPException(status_code=400, detail=msg)
        
        # 获取图片信息
        image_info = ImageValidator.get_image_info(image_bytes)
        
        # 记录请求
        log.info(f"图片问答请求: {question[:50] if question else '无问题'} | 语气: {tone} | 图片: {image.filename}")
        
        # RAG检索（如果有问题）
        rag_context = ""
        if question:
            rag_context = rag_service.build_prompt_context(question)
        
        # 构建prompt
        if question:
            if rag_context:
                prompt = f"{rag_context}\n\n问题: {question}\n请根据参考规则和图片内容回答问题。"
            else:
                prompt = f"问题: {question}\n请根据图片内容回答问题。"
        else:
            prompt = "请描述这张图片的内容。"
        
        # 加载对应语气的LoRA
        model_service.load_lora(tone)
        
        # 模型推理（多模态）
        answer = model_service.generate(prompt, image_bytes)
        
        # 记录响应
        log.info(f"图片问答完成: {answer[:50]}...")
        
        return JSONResponse(content={
            "success": True,
            "answer": answer,
            "tone": tone,
            "rag_context": rag_context,
            "image_info": image_info
        })
    
    except HTTPException as e:
        log.error(f"图片问答错误: {e.detail}")
        raise
    except Exception as e:
        log.error(f"图片问答异常: {str(e)}")
        raise HTTPException(status_code=500, detail=f"服务器内部错误: {str(e)}")

@router.get("/api/status", response_model=StatusResponse, summary="模型状态查询")
async def status(request: Request):
    """
    查询服务状态接口
    
    Returns:
        模型状态、RAG状态和系统信息
    """
    try:
        # 验证Token
        await Security.verify_token(request)
        
        # 获取模型状态
        model_status = model_service.get_stats()
        
        # 获取RAG状态
        rag_status = rag_service.get_stats()
        
        # 获取系统信息
        system_info = {
            "available_tones": [
                {"type": tone, "description": ToneType.get_tone_description(tone)}
                for tone in ToneType.all()
            ],
            "request_timeout": REQUEST_TIMEOUT
        }
        
        log.info("状态查询")
        
        return JSONResponse(content={
            "success": True,
            "model_status": model_status,
            "rag_status": rag_status,
            "system_info": system_info
        })
    
    except HTTPException as e:
        log.error(f"状态查询错误: {e.detail}")
        raise
    except Exception as e:
        log.error(f"状态查询异常: {str(e)}")
        raise HTTPException(status_code=500, detail=f"服务器内部错误: {str(e)}")

@router.get("/", summary="健康检查")
async def health_check():
    """
    健康检查接口
    """
    return {"status": "ok", "service": "Board Game AI Assistant"}