"""
桌游AI助手后端服务主入口
技术栈：Python + FastAPI + Qwen-VL-4B + 4bit量化 + LoRA + RAG
"""
import time
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from routes.api import router
from config import APP_HOST, APP_PORT, CORS_ORIGINS
from utils.logger import log, log_request

# 创建FastAPI应用
app = FastAPI(
    title="桌游AI助手",
    description="基于Qwen-VL-4B的桌游问答助手，支持文字问答、图片识图、多种语气切换",
    version="1.0.0"
)

# 添加CORS中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(router)

# 请求日志中间件
@app.middleware("http")
async def log_middleware(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    response_time = (time.time() - start_time) * 1000
    
    # 获取客户端IP
    client_ip = request.client.host if request.client else "unknown"
    
    # 记录请求日志
    log_request(
        client_ip=client_ip,
        method=request.method,
        path=str(request.url.path),
        status_code=response.status_code,
        response_time=response_time
    )
    
    return response

# 异常处理
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    log.error(f"全局异常: {str(exc)}")
    return {"success": False, "error": str(exc)}

if __name__ == "__main__":
    import uvicorn
    
    log.info(f"启动桌游AI助手服务")
    log.info(f"服务地址: http://{APP_HOST}:{APP_PORT}")
    log.info(f"API文档: http://{APP_HOST}:{APP_PORT}/docs")
    log.info(f"支持ZeroTier虚拟局域网访问")
    
    uvicorn.run(
        "main:app",
        host=APP_HOST,
        port=APP_PORT,
        reload=False,
        timeout_keep_alive=60
    )