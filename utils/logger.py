"""
日志工具模块
"""
import sys
from loguru import logger
from config import LOG_LEVEL, LOG_FILE

class Logger:
    def __init__(self):
        # 移除默认处理器
        logger.remove()
        
        # 添加控制台输出
        logger.add(
            sys.stdout,
            level=LOG_LEVEL,
            format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>"
        )
        
        # 添加文件输出
        logger.add(
            LOG_FILE,
            level=LOG_LEVEL,
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
            rotation="10 MB",
            retention="7 days",
            compression="zip"
        )
    
    def get_logger(self):
        return logger

# 创建全局日志实例
log = Logger().get_logger()

def log_request(client_ip: str, method: str, path: str, status_code: int, response_time: float):
    """
    记录请求日志
    """
    log.info(
        f"Request | IP: {client_ip} | Method: {method} | Path: {path} | Status: {status_code} | Time: {response_time:.2f}ms"
    )