"""
模块一：BoardGameCapital 桌游清单生成
从 https://www.boardgamecapital.com/board-game-rules.htm 提取所有桌游名称
"""
import csv
import re
import time
import os
import random
from typing import List, Dict, Optional
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

import config
from utils import log, http_session, sanitize_filename, ensure_dir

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


def fetch_page(url: str) -> Optional[BeautifulSoup]:
    """发起HTTP请求并返回BeautifulSoup对象"""
    global consecutive_failures

    if consecutive_failures >= config.CONSECUTIVE_FAILURES_FOR_LONG_PAUSE:
        log.warning(f"连续失败 {consecutive_failures} 次，触发长暂停 {config.LONG_PAUSE_AFTER_FAILURE} 秒")
        time.sleep(config.LONG_PAUSE_AFTER_FAILURE)
        consecutive_failures = 0

    session = http_session()
    retries = 0

    while retries < config.MAX_RETRIES:
        try:
            response = session.get(
                url,
                headers=config.build_headers(),
                proxies=config.PROXIES,
                timeout=(config.REQUEST_CONNECT_TIMEOUT, config.REQUEST_TIMEOUT)
            )
            response.raise_for_status()
            consecutive_failures = 0
            return BeautifulSoup(response.text, "lxml")

        except requests.exceptions.HTTPError as e:
            status = e.response.status_code if e.response else "unknown"
            log.warning(f"HTTP错误 [{status}]: {url}，重试 ({retries + 1}/{config.MAX_RETRIES})")
            consecutive_failures += 1

        except requests.exceptions.RequestException as e:
            log.warning(f"请求异常: {url}，原因: {e}，重试 ({retries + 1}/{config.MAX_RETRIES})")
            consecutive_failures += 1

        retries += 1
        if retries < config.MAX_RETRIES:
            exponential_backoff(retries)
            random_delay()

    log.error(f"请求失败，已达最大重试次数: {url}")
    return None


def extract_game_list(soup: BeautifulSoup) -> List[Dict]:
    """
    从页面中提取所有桌游名称和对应的slug
    链接格式: https://www.boardgamecapital.com/{slug}-rules.htm
    链接文本: 桌游名称
    """
    games = []
    if not soup:
        return games

    try:
        links = soup.find_all("a", href=True)
        log.info(f"页面共找到 {len(links)} 个链接")

        seen_slugs = set()
        for link in links:
            href = link.get("href", "")
            text = link.get_text(strip=True)

            # 匹配规则书页面链接
            if not href.endswith("-rules.htm"):
                continue

            # 提取slug（文件名去掉-rules.htm后缀）
            match = re.search(r"/([^/]+)-rules\.htm$", href)
            if not match:
                continue

            slug = match.group(1)
            if slug in seen_slugs:
                continue

            # 过滤掉分类页面
            if slug in ["board-game", "party-game", "dice-card-game", "childrens-game"]:
                continue

            # 链接文本就是桌游名称
            game_name = text if text else slug.replace("-", " ").title()

            seen_slugs.add(slug)
            games.append({
                "game_name": game_name,
                "slug": slug,
                "rules_url": f"https://www.boardgamecapital.com/{slug}-rules.htm",
                "pdf_url": f"https://www.boardgamecapital.com/game_rules/{slug}.pdf"
            })

        log.info(f"提取到 {len(games)} 个桌游")

    except Exception as e:
        log.error(f"提取桌游列表异常: {e}")

    return games


def save_to_csv(games: List[Dict], output_path: str = config.OUTPUT_CSV_PATH):
    """将桌游列表保存为CSV文件"""
    if not games:
        log.warning("没有数据需要保存")
        return

    fieldnames = ["game_name", "slug", "rules_url", "pdf_url"]

    try:
        with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(games)

        log.info(f"成功保存 {len(games)} 条数据到 {output_path}")

    except Exception as e:
        log.error(f"保存CSV失败: {e}")


def main():
    """主入口：爬取BoardGameCapital桌游列表"""
    log.info("=" * 50)
    log.info("开始爬取 BoardGameCapital 桌游清单")
    log.info("=" * 50)

    soup = fetch_page(config.BGC_RULES_LIST_URL)
    if not soup:
        log.error("无法获取页面，程序退出")
        return

    games = extract_game_list(soup)

    if not games:
        log.error("未提取到任何桌游数据，程序退出")
        return

    save_to_csv(games)
    log.info("=" * 50)
    log.info(f"任务完成，共输出 {len(games)} 条记录")
    log.info("=" * 50)


if __name__ == "__main__":
    main()