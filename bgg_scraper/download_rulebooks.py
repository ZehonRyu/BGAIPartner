"""
模块二：BoardGameCapital 规则说明书批量下载
读取桌游清单，逐一下载各桌游官方规则书PDF
支持断点续传、异常处理、频率控制
"""
import csv
import re
import time
import os
import random
from typing import List, Dict, Optional
from urllib.parse import urljoin

import requests

import config
from utils import log, http_session, sanitize_filename, ensure_dir

# 全局连续失败计数
consecutive_failures = 0


def random_delay():
    """随机等待时间"""
    delay = random.uniform(config.REQUEST_DELAY_MIN, config.REQUEST_DELAY_MAX)
    time.sleep(delay)


def exponential_backoff(retry_count: int):
    """指数退避"""
    wait_time = (retry_count ** 2) * config.RETRY_BACKOFF
    jitter = random.uniform(0, wait_time * 0.2)
    wait_time += jitter
    log.info(f"等待 {wait_time:.1f} 秒后重试...")
    time.sleep(wait_time)


def check_consecutive_failures():
    """检查连续失败次数，超过阈值则触发长暂停"""
    global consecutive_failures
    if consecutive_failures >= config.CONSECUTIVE_FAILURES_FOR_LONG_PAUSE:
        log.warning(f"连续失败 {consecutive_failures} 次，触发长暂停 {config.LONG_PAUSE_AFTER_FAILURE} 秒")
        time.sleep(config.LONG_PAUSE_AFTER_FAILURE)
        consecutive_failures = 0


def download_pdf(pdf_url: str, save_path: str, game_name: str) -> bool:
    """
    下载PDF文件，支持断点续传
    """
    global consecutive_failures

    if os.path.exists(save_path):
        log.info(f"文件已存在，跳过下载: {game_name}")
        consecutive_failures = 0
        return True

    session = http_session()
    retries = 0

    while retries < config.MAX_RETRIES:
        try:
            response = session.get(
                pdf_url,
                headers=config.build_headers(),
                proxies=config.PROXIES,
                timeout=(config.REQUEST_CONNECT_TIMEOUT, config.REQUEST_TIMEOUT),
                stream=True
            )
            response.raise_for_status()

            # 检查是否是PDF（Content-Type或内容头）
            content_type = response.headers.get("Content-Type", "")
            if "pdf" not in content_type.lower() and len(response.content) > 0:
                # 检查内容开头是否有PDF标识
                if response.content[:5] != b"%PDF-":
                    log.warning(f"下载内容不是PDF格式 [{game_name}]: {content_type}")
                    # 有些网站返回HTML 404页面，跳过
                    if len(response.content) < 10000:
                        log.warning(f"文件太小，可能是404页面: {pdf_url}")
                        return False

            ensure_dir(os.path.dirname(save_path))

            with open(save_path, "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)

            file_size = os.path.getsize(save_path)
            log.info(f"下载成功: {game_name} ({file_size / 1024:.1f} KB)")

            consecutive_failures = 0
            return True

        except requests.exceptions.HTTPError as e:
            status = e.response.status_code if e.response else "unknown"
            if status == 404:
                log.warning(f"PDF不存在 [{status}]: {game_name}")
                consecutive_failures = 0
                return False
            log.warning(f"HTTP错误 [{status}]: {game_name}，重试 ({retries + 1}/{config.MAX_RETRIES})")
            consecutive_failures += 1

        except requests.exceptions.RequestException as e:
            log.warning(f"请求异常: {game_name}，原因: {e}，重试 ({retries + 1}/{config.MAX_RETRIES})")
            consecutive_failures += 1

        except OSError as e:
            log.error(f"文件写入失败: {save_path}，原因: {e}")
            consecutive_failures = 0
            return False

        retries += 1
        if retries < config.MAX_RETRIES:
            exponential_backoff(retries)
            random_delay()

    log.error(f"下载失败，已达最大重试次数: {game_name}")
    if os.path.exists(save_path) and os.path.getsize(save_path) == 0:
        os.remove(save_path)
    return False


def process_single_game(game: Dict) -> Dict:
    """
    处理单个桌游的规则书下载
    """
    game_name = game["game_name"]
    slug = game["slug"]
    pdf_url = game.get("pdf_url", "")

    if not pdf_url:
        # 根据slug构建PDF URL
        pdf_url = config.BGC_PDF_URL_TEMPLATE.format(slug=slug)

    result = {
        "game_name": game_name,
        "slug": slug,
        "status": "pending",
        "downloaded": 0,
        "failed": 0
    }

    log.info("-" * 40)
    log.info(f"处理游戏: {game_name}")

    # 清理文件名
    safe_name = sanitize_filename(game_name)
    pdf_filename = f"{safe_name}.pdf"
    save_path = os.path.join(config.RULEBOOKS_ROOT, pdf_filename)

    success = download_pdf(pdf_url, save_path, game_name)

    if success:
        result["status"] = "success"
        result["downloaded"] = 1
    else:
        result["status"] = "failed"
        result["failed"] = 1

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
                    "game_name": row.get("game_name", "").strip(),
                    "slug": row.get("slug", "").strip(),
                    "pdf_url": row.get("pdf_url", "").strip()
                })
        log.info(f"读取到 {len(games)} 个桌游")
    except Exception as e:
        log.error(f"读取CSV失败: {e}")

    return games


def print_summary(results: List[Dict]):
    """输出最终统计报告"""
    total = len(results)
    success = sum(1 for r in results if r["status"] == "success")
    failed = sum(1 for r in results if r["status"] == "failed")

    log.info("=" * 50)
    log.info("规则书下载任务统计")
    log.info("=" * 50)
    log.info(f"总桌游数:     {total}")
    log.info(f"下载成功:     {success}")
    log.info(f"下载失败:     {failed}")
    log.info("=" * 50)


def main():
    """主入口：读取清单并批量下载规则书"""
    log.info("=" * 50)
    log.info("开始批量下载 BoardGameCapital 规则说明书")
    log.info("=" * 50)

    games = read_game_list()
    if not games:
        log.error("未读取到桌游清单，程序退出")
        return

    ensure_dir(config.RULEBOOKS_ROOT)

    # 应用下载数量限制
    if config.DOWNLOAD_LIMIT > 0:
        games = games[:config.DOWNLOAD_LIMIT]
        log.info(f"下载数量限制为 {config.DOWNLOAD_LIMIT}，仅处理前 {len(games)} 个桌游")

    results = []
    for i, game in enumerate(games, 1):
        log.info(f"\n[{i}/{len(games)}]")
        result = process_single_game(game)
        results.append(result)

        if i < len(games):
            random_delay()

    print_summary(results)
    log.info("=" * 50)
    log.info("全部任务执行完毕")
    log.info("=" * 50)


if __name__ == "__main__":
    main()