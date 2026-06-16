"""
BGG爬虫业务参数配置
所有业务参数集中管理，代码中禁止写死数值
"""
import os
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# === 请求头配置（从.env读取）===
USER_AGENT = os.getenv("USER_AGENT", "")
REFERER = os.getenv("REFERER", "https://boardgamegeek.com/")

# 代理配置
PROXY_HTTP = os.getenv("PROXY_HTTP", "")
PROXY_HTTPS = os.getenv("PROXY_HTTPS", "")
PROXIES = {}
if PROXY_HTTP:
    PROXIES["http"] = PROXY_HTTP
if PROXY_HTTPS:
    PROXIES["https"] = PROXY_HTTPS

# 鉴权Token
BGG_AUTH_TOKEN = os.getenv("BGG_AUTH_TOKEN", "")

# 请求超时
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", 30))
REQUEST_CONNECT_TIMEOUT = int(os.getenv("REQUEST_CONNECT_TIMEOUT", 10))

# === 业务参数 ===

# 排行榜爬取数量
TOP_N = 100

# 请求间隔（秒），必须≥3秒避免触发反爬
REQUEST_DELAY = 3

# 请求重试次数
MAX_RETRIES = 3

# 重试等待基数（秒），实际等待时间为 retry_count * RETRY_BACKOFF
RETRY_BACKOFF = 5

# BGG排行榜URL模板
BGG_BROWSE_URL = "https://boardgamegeek.com/browse/boardgame"

# BGG游戏详情页URL模板（用于提取ID）
BGG_GAME_URL_PATTERN = r"^/boardgame/(\d+)"

# BGG游戏文件页URL模板
BGG_FILES_URL_TEMPLATE = "https://boardgamegeek.com/boardgame/{game_id}/files"

# 输出文件路径
OUTPUT_CSV_PATH = "bgg_top_list.csv"

# 规则书保存根目录
RULEBOOKS_ROOT = "rulebooks"

# 规则书关键词过滤（文件名匹配）
RULEBOOK_KEYWORDS = ["rulebook", "rules", "manual", "rule"]

# 规则书文件格式白名单
RULEBOOK_EXTENSIONS = [".pdf"]

# 是否下载所有匹配的规则书（True: 下载全部匹配文件；False: 仅下载第一个）
DOWNLOAD_ALL_MATCHES = False

# 请求头字典（运行时构建）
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
    if BGG_AUTH_TOKEN:
        headers["Authorization"] = f"Bearer {BGG_AUTH_TOKEN}"
    return headers