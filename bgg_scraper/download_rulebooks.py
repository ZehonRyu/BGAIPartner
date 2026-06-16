"""
模块二：BGG规则说明书批量下载
读取Top清单，逐一下载各桌游官方规则书PDF
支持断点续传、异常处理、频率控制
"""
import csv
import re
import time
import os
from typing import List, Dict, Optional
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

import config
from utils import log, http_session, sanitize_filename, ensure_dir


def fetch_page(url: str) -> Optional[BeautifulSoup]:
    """
    发起HTTP请求并返回BeautifulSoup对象，包含重试机制
    """
    session = http_session()
    retries = 0
    last_exception = None

    while retries < config.MAX_RETRIES:
        try:
            response = session.get(
                url,
                headers=config.build_headers(),
                proxies=config.PROXIES,
                timeout=(config.REQUEST_CONNECT_TIMEOUT, config.REQUEST_TIMEOUT)
            )
            response.raise_for_status()
            return BeautifulSoup(response.text, "lxml")

        except requests.exceptions.HTTPError as e:
            status = e.response.status_code if e.response else "unknown"
            if status == 404:
                log.warning(f"页面不存在 [{status}]: {url}")
                return None
            log.warning(f"HTTP错误 [{status}]: {url}，重试 ({retries + 1}/{config.MAX_RETRIES})")
            last_exception = e

        except requests.exceptions.RequestException as e:
            log.warning(f"请求异常: {url}，原因: {e}，重试 ({retries + 1}/{config.MAX_RETRIES})")
            last_exception = e

        retries += 1
        if retries < config.MAX_RETRIES:
            wait_time = retries * config.RETRY_BACKOFF
            log.info(f"等待 {wait_time} 秒后重试...")
            time.sleep(wait_time)

    log.error(f"请求失败，已达最大重试次数: {url}")
    return None


def parse_files_page(soup: BeautifulSoup, game_id: str, game_name: str) -> List[Dict]:
    """
    解析游戏文件页，筛选出规则书文件
    返回匹配的文件列表，按相关性排序
    """
    matches = []
    if not soup:
        return matches

    try:
        # 定位文件列表区域
        files_table = soup.find("table", class_="forum_table")
        if not files_table:
            files_table = soup.find("table", {"summary": "files listing"})
        if not files_table:
            # 尝试新版页面结构
            files_section = soup.find("div", class_="files")
            if files_section:
                rows = files_section.find_all("div", class_=re.compile("fileitem|file"))
            else:
                rows = []
        else:
            rows = files_table.find_all("tr")

        for row in rows:
            try:
                # 提取文件链接
                link = row.find("a", href=re.compile(r"/file/"))
                if not link:
                    continue

                file_name = link.get_text(strip=True)
                href = link.get("href", "")
                if not href.startswith("/"):
                    continue

                file_url = urljoin("https://boardgamegeek.com", href)

                # 筛选规则书：关键词 + 扩展名
                file_name_lower = file_name.lower()
                has_keyword = any(kw in file_name_lower for kw in config.RULEBOOK_KEYWORDS)
                has_extension = any(file_name_lower.endswith(ext) for ext in config.RULEBOOK_EXTENSIONS)

                if not (has_keyword and has_extension):
                    continue

                # 计算相关性得分（关键词匹配越多，得分越高）
                score = sum(1 for kw in config.RULEBOOK_KEYWORDS if kw in file_name_lower)
                # rulebook 精确匹配给予更高权重
                if "rulebook" in file_name_lower:
                    score += 5
                if "rules" in file_name_lower:
                    score += 3

                matches.append({
                    "file_name": file_name,
                    "file_url": file_url,
                    "score": score
                })

            except Exception as e:
                log.warning(f"解析文件行异常: {e}")
                continue

        # 按相关性得分降序排列
        matches.sort(key=lambda x: x["score"], reverse=True)
        log.info(f"游戏 [{game_name}] 匹配到 {len(matches)} 个规则书文件")

    except Exception as e:
        log.error(f"解析文件页异常 [{game_id}]: {e}")

    return matches


def download_file(file_url: str, save_path: str, file_name: str) -> bool:
    """
    下载单个文件到指定路径，支持断点续传
    """
    # 检查文件是否已存在
    if os.path.exists(save_path):
        log.info(f"文件已存在，跳过下载: {file_name}")
        return True

    session = http_session()
    retries = 0

    while retries < config.MAX_RETRIES:
        try:
            response = session.get(
                file_url,
                headers=config.build_headers(),
                proxies=config.PROXIES,
                timeout=(config.REQUEST_CONNECT_TIMEOUT, config.REQUEST_TIMEOUT),
                stream=True
            )
            response.raise_for_status()

            # 确保目录存在
            ensure_dir(os.path.dirname(save_path))

            # 流式写入
            with open(save_path, "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)

            file_size = os.path.getsize(save_path)
            log.info(f"下载成功: {file_name} ({file_size / 1024:.1f} KB)")
            return True

        except requests.exceptions.HTTPError as e:
            status = e.response.status_code if e.response else "unknown"
            log.warning(f"下载失败 [{status}]: {file_name}，重试 ({retries + 1}/{config.MAX_RETRIES})")

        except requests.exceptions.RequestException as e:
            log.warning(f"下载异常: {file_name}，原因: {e}，重试 ({retries + 1}/{config.MAX_RETRIES})")

        except OSError as e:
            log.error(f"文件写入失败: {save_path}，原因: {e}")
            return False

        retries += 1
        if retries < config.MAX_RETRIES:
            wait_time = retries * config.RETRY_BACKOFF
            log.info(f"等待 {wait_time} 秒后重试下载...")
            time.sleep(wait_time)

    log.error(f"下载失败，已达最大重试次数: {file_name}")
    # 清理可能的不完整文件
    if os.path.exists(save_path) and os.path.getsize(save_path) == 0:
        os.remove(save_path)
    return False


def process_single_game(game: Dict) -> Dict:
    """
    处理单个游戏的规则书下载
    返回统计信息
    """
    game_id = game["game_id"]
    game_name = game["game_name"]
    result = {
        "game_id": game_id,
        "game_name": game_name,
        "status": "pending",
        "downloaded": 0,
        "skipped": 0,
        "failed": 0
    }

    log.info("-" * 40)
    log.info(f"处理游戏 [{game_id}] {game_name}")

    # 构建文件页URL
    files_url = config.BGG_FILES_URL_TEMPLATE.format(game_id=game_id)

    # 请求文件页
    soup = fetch_page(files_url)
    if not soup:
        log.error(f"无法获取文件页: {game_name}")
        result["status"] = "page_error"
        return result

    # 解析规则书文件
    rulebooks = parse_files_page(soup, game_id, game_name)
    if not rulebooks:
        log.warning(f"未找到规则书文件: {game_name}")
        result["status"] = "no_files"
        return result

    # 构建保存目录: rulebooks/{game_id}_{game_name}/
    safe_name = sanitize_filename(game_name)
    save_dir = os.path.join(config.RULEBOOKS_ROOT, f"{game_id}_{safe_name}")
    ensure_dir(save_dir)

    # 确定要下载的文件数量
    if config.DOWNLOAD_ALL_MATCHES:
        targets = rulebooks
    else:
        targets = rulebooks[:1]  # 仅下载匹配度最高的第一个

    for item in targets:
        file_name = sanitize_filename(item["file_name"])
        save_path = os.path.join(save_dir, file_name)

        success = download_file(item["file_url"], save_path, file_name)
        if success:
            if os.path.exists(save_path):
                result["downloaded"] += 1
            else:
                result["skipped"] += 1
        else:
            result["failed"] += 1

        # 每个文件下载后休眠
        time.sleep(config.REQUEST_DELAY)

    if result["failed"] == 0 and result["downloaded"] > 0:
        result["status"] = "success"
    elif result["downloaded"] > 0:
        result["status"] = "partial"
    else:
        result["status"] = "failed"

    log.info(f"完成 [{game_name}]: 下载{result['downloaded']} 跳过{result['skipped']} 失败{result['failed']}")
    return result


def read_game_list(csv_path: str = config.OUTPUT_CSV_PATH) -> List[Dict]:
    """
    读取模块一生成的CSV清单
    """
    games = []
    if not os.path.exists(csv_path):
        log.error(f"清单文件不存在: {csv_path}，请先运行 get_top_list.py")
        return games

    try:
        with open(csv_path, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                games.append({
                    "game_id": row.get("game_id", "").strip(),
                    "game_name": row.get("game_name", "").strip()
                })
        log.info(f"读取到 {len(games)} 个游戏")
    except Exception as e:
        log.error(f"读取CSV失败: {e}")

    return games


def print_summary(results: List[Dict]):
    """
    输出最终统计报告
    """
    total = len(results)
    success = sum(1 for r in results if r["status"] == "success")
    partial = sum(1 for r in results if r["status"] == "partial")
    failed = sum(1 for r in results if r["status"] in ["failed", "page_error"])
    no_files = sum(1 for r in results if r["status"] == "no_files")

    total_downloaded = sum(r["downloaded"] for r in results)
    total_skipped = sum(r["skipped"] for r in results)
    total_failed = sum(r["failed"] for r in results)

    log.info("=" * 50)
    log.info("规则书下载任务统计")
    log.info("=" * 50)
    log.info(f"总游戏数:     {total}")
    log.info(f"完全成功:     {success}")
    log.info(f"部分成功:     {partial}")
    log.info(f"下载失败:     {failed}")
    log.info(f"无规则文件:   {no_files}")
    log.info("-" * 50)
    log.info(f"总下载数:     {total_downloaded}")
    log.info(f"总跳过数:     {total_skipped}")
    log.info(f"总失败数:     {total_failed}")
    log.info("=" * 50)


def main():
    """
    主入口：读取清单并批量下载规则书
    """
    log.info("=" * 50)
    log.info("开始批量下载BGG规则说明书")
    log.info("=" * 50)

    # 读取游戏清单
    games = read_game_list()
    if not games:
        log.error("未读取到游戏清单，程序退出")
        return

    # 确保保存根目录存在
    ensure_dir(config.RULEBOOKS_ROOT)

    results = []
    for i, game in enumerate(games, 1):
        log.info(f"\n[{i}/{len(games)}]")
        result = process_single_game(game)
        results.append(result)

        # 每个游戏处理完后休眠（除最后一个）
        if i < len(games):
            time.sleep(config.REQUEST_DELAY)

    print_summary(results)
    log.info("=" * 50)
    log.info("全部任务执行完毕")
    log.info("=" * 50)


if __name__ == "__main__":
    main()