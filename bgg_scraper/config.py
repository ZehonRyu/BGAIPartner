"""
BoardGameCapital 爬虫业务参数配置
所有业务参数集中管理，代码中禁止写死数值
"""
import os
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# === 请求头配置（从.env读取）===
USER_AGENT = os.getenv("USER_AGENT", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
REFERER = os.getenv("REFERER", "https://www.boardgamecapital.com/")

# 代理配置
PROXY_HTTP = os.getenv("PROXY_HTTP", "")
PROXY_HTTPS = os.getenv("PROXY_HTTPS", "")
PROXIES = {}
if PROXY_HTTP:
    PROXIES["http"] = PROXY_HTTP
if PROXY_HTTPS:
    PROXIES["https"] = PROXY_HTTPS

# 鉴权Token
BGC_AUTH_TOKEN = os.getenv("BGC_AUTH_TOKEN", "")

# 请求超时
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", 30))
REQUEST_CONNECT_TIMEOUT = int(os.getenv("REQUEST_CONNECT_TIMEOUT", 10))

# === 业务参数 ===

# 请求间隔（秒）
REQUEST_DELAY = 2

# 请求间隔随机范围（秒）
REQUEST_DELAY_MIN = 1
REQUEST_DELAY_MAX = 3

# 请求重试次数
MAX_RETRIES = 3

# 重试等待基数（秒）
RETRY_BACKOFF = 3

# 请求失败后长暂停时间（秒）
LONG_PAUSE_AFTER_FAILURE = 30

# 连续失败多少次后触发长暂停
CONSECUTIVE_FAILURES_FOR_LONG_PAUSE = 5

# === BoardGameCapital 网站配置 ===

# 主页面URL（包含所有桌游名称列表）
BGC_RULES_LIST_URL = "https://www.boardgamecapital.com/board-game-rules.htm"

# 规则书列表页URL模板（{game_name} 需要替换为桌游名称的slug）
BGC_RULES_PAGE_URL_TEMPLATE = "https://www.boardgamecapital.com/{slug}-rules.htm"

# 规则书PDF下载URL模板
BGC_PDF_URL_TEMPLATE = "https://www.boardgamecapital.com/game_rules/{slug}.pdf"

# 输出文件路径
OUTPUT_CSV_PATH = "bgc_top_list.csv"

# 规则书保存根目录
RULEBOOKS_ROOT = "rulebooks"

# 下载数量限制（0表示下载全部，>0表示仅下载前N个用于测试）
DOWNLOAD_LIMIT = 0

# 请求头字典
def build_headers():
    """构建标准请求头"""
    headers = {
        "User-Agent": USER_AGENT,
        "Referer": REFERER,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
        "Accept-Encoding": "gzip, deflate, br",
        "DNT": "1",
        "Connection": "keep-alive",
    }
    if BGC_AUTH_TOKEN:
        headers["Authorization"] = f"Bearer {BGC_AUTH_TOKEN}"
    return headers