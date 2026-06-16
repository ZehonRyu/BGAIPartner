"""
BGG爬虫通用工具模块
"""
import os
import re
import logging
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


def setup_logger(name: str = "bgg_scraper") -> logging.Logger:
    """
    配置统一日志器，输出到控制台
    """
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    formatter = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    handler = logging.StreamHandler()
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    return logger


log = setup_logger()


def http_session() -> requests.Session:
    """
    创建带有连接池的HTTP会话
    """
    session = requests.Session()
    adapter = HTTPAdapter(
        pool_connections=1,
        pool_maxsize=1,
        max_retries=Retry(
            total=0,  # 由业务层控制重试，此处关闭urllib3自动重试
            backoff_factor=0
        )
    )
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


def sanitize_filename(filename: str) -> str:
    """
    清洗文件名中的非法字符，适配Windows路径规范
    """
    # Windows非法字符: < > : " / \ | ? *
    sanitized = re.sub(r'[<>:"/\\|?*]', '_', filename)
    # 去除首尾空格和点
    sanitized = sanitized.strip(" .")
    # 限制长度
    if len(sanitized) > 200:
        name, ext = os.path.splitext(sanitized)
        sanitized = name[:200 - len(ext)] + ext
    return sanitized


def ensure_dir(directory: str) -> str:
    """
    确保目录存在，不存在则创建
    """
    os.makedirs(directory, exist_ok=True)
    return directory