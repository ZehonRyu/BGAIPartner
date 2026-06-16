"""
模块一：BGG Top100桌游清单生成
支持两种方案：
1. 官方CSV数据Dump（优先）
2. 网页爬取（备选）
"""
import csv
import re
import time
import os
from typing import List, Dict, Optional
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

import config
from utils import log, http_session, sanitize_filename, ensure_dir


def fetch_page(url: str, params: dict = None) -> Optional[BeautifulSoup]:
    """
    发起HTTP请求并返回BeautifulSoup对象
    包含重试机制与异常处理
    """
    session = http_session()
    retries = 0
    last_exception = None

    while retries < config.MAX_RETRIES:
        try:
            response = session.get(
                url,
                params=params,
                headers=config.build_headers(),
                proxies=config.PROXIES,
                timeout=(config.REQUEST_CONNECT_TIMEOUT, config.REQUEST_TIMEOUT)
            )
            response.raise_for_status()
            return BeautifulSoup(response.text, "lxml")

        except requests.exceptions.HTTPError as e:
            status = e.response.status_code if e.response else "unknown"
            log.warning(f"HTTP错误 [{status}]: {url}，尝试重试 ({retries + 1}/{config.MAX_RETRIES})")
            last_exception = e

        except requests.exceptions.RequestException as e:
            log.warning(f"请求异常: {url}，原因: {e}，尝试重试 ({retries + 1}/{config.MAX_RETRIES})")
            last_exception = e

        retries += 1
        if retries < config.MAX_RETRIES:
            wait_time = retries * config.RETRY_BACKOFF
            log.info(f"等待 {wait_time} 秒后重试...")
            time.sleep(wait_time)

    log.error(f"请求失败，已达最大重试次数: {url}，最后异常: {last_exception}")
    return None


def parse_rank_page(soup: BeautifulSoup) -> List[Dict]:
    """
    解析BGG排行榜页面，提取桌游信息
    """
    games = []
    if not soup:
        return games

    try:
        # 定位排名表格主体
        collection_table = soup.find("div", id="collection")
        if not collection_table:
            log.error("页面中未找到排名表格 (#collection)")
            return games

        rows = collection_table.find_all("tr", attrs={"id": True})
        log.info(f"解析到 {len(rows)} 行数据")

        for row in rows:
            try:
                cells = row.find_all("td")
                if len(cells) < 6:
                    continue

                # 排名列 (第1列)
                rank_cell = cells[0]
                rank_text = rank_cell.get_text(strip=True)
                if not rank_text.isdigit():
                    continue
                rank = int(rank_text)

                # 标题列 (第2列) — 包含缩略图、名称、年份和详情链接
                title_cell = cells[1]
                title_link = title_cell.find("a", class_="primary")
                if not title_link:
                    continue

                game_name = title_link.get_text(strip=True)
                href = title_link.get("href", "")

                # 从链接中提取游戏ID，格式: /boardgame/{id}/{slug}
                match = re.match(config.BGG_GAME_URL_PATTERN, href)
                if not match:
                    continue
                game_id = match.group(1)

                # 提取年份 (括号中的数字)
                year_span = title_cell.find("span", class_="smallerfont")
                year = ""
                if year_span:
                    year_text = year_span.get_text(strip=True)
                    year_match = re.search(r"\((\d{4})\)", year_text)
                    if year_match:
                        year = year_match.group(1)

                # Geek Rating (第3列)
                geek_rating = cells[2].get_text(strip=True)

                # Avg Rating (第4列)
                avg_rating = cells[3].get_text(strip=True)

                # Num Voters (第5列)
                num_voters = cells[4].get_text(strip=True).replace(",", "")

                games.append({
                    "game_id": game_id,
                    "game_name": game_name,
                    "year": year,
                    "rank": rank,
                    "geek_rating": geek_rating,
                    "avg_rating": avg_rating,
                    "num_voters": num_voters
                })

            except Exception as e:
                log.warning(f"解析单行数据异常: {e}")
                continue

    except Exception as e:
        log.error(f"解析页面异常: {e}")

    return games


def scrape_top_list(target_n: int = config.TOP_N) -> List[Dict]:
    """
    通过网页爬取BGG排行榜前N名
    BGG每页显示100条，默认只需请求1页
    """
    all_games = []
    page = 1

    while len(all_games) < target_n:
        log.info(f"正在请求排行榜第 {page} 页...")
        url = config.BGG_BROWSE_URL
        params = {"page": page}

        soup = fetch_page(url, params)
        if not soup:
            log.error(f"获取第 {page} 页失败，终止爬取")
            break

        games = parse_rank_page(soup)
        if not games:
            log.warning(f"第 {page} 页未解析到数据，终止爬取")
            break

        all_games.extend(games)
        log.info(f"第 {page} 页解析完成，累计获取 {len(all_games)} 条")

        if len(all_games) >= target_n:
            break

        page += 1
        time.sleep(config.REQUEST_DELAY)

    # 截取前N名并按排名排序
    result = sorted(all_games, key=lambda x: x["rank"])[:target_n]
    return result


def read_official_csv(csv_path: str) -> List[Dict]:
    """
    读取BGG官方CSV数据Dump文件
    筛选 type=boardgame 的桌游本体，按排名升序取前N名
    """
    games = []
    if not os.path.exists(csv_path):
        log.warning(f"官方CSV文件不存在: {csv_path}")
        return games

    try:
        with open(csv_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                # 筛选桌游本体
                if row.get("type", "").strip().lower() != "boardgame":
                    continue

                # 只取有排名的记录
                rank_str = row.get("rank", "").strip()
                if not rank_str or not rank_str.isdigit():
                    continue

                rank = int(rank_str)
                if rank > config.TOP_N:
                    continue

                games.append({
                    "game_id": row.get("id", "").strip(),
                    "game_name": row.get("name", "").strip(),
                    "year": row.get("yearpublished", "").strip(),
                    "rank": rank,
                    "geek_rating": row.get("bayesaverage", "").strip(),
                    "avg_rating": row.get("average", "").strip(),
                    "num_voters": row.get("usersrated", "").strip()
                })

        games = sorted(games, key=lambda x: x["rank"])
        log.info(f"从官方CSV读取到 {len(games)} 条记录")

    except Exception as e:
        log.error(f"读取官方CSV异常: {e}")

    return games


def save_to_csv(games: List[Dict], output_path: str = config.OUTPUT_CSV_PATH):
    """
    将游戏列表保存为CSV文件，使用utf-8-sig编码兼容Excel
    """
    if not games:
        log.warning("没有数据需要保存")
        return

    fieldnames = ["game_id", "game_name", "year", "rank", "geek_rating", "avg_rating", "num_voters"]

    try:
        with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(games)

        log.info(f"成功保存 {len(games)} 条数据到 {output_path}")

    except Exception as e:
        log.error(f"保存CSV失败: {e}")


def main():
    """
    主入口：优先读取官方CSV，否则爬取网页
    """
    log.info("=" * 50)
    log.info("开始生成BGG Top桌游清单")
    log.info("=" * 50)

    # 方案一：尝试读取官方CSV
    official_csv_path = os.path.join(os.path.dirname(__file__), "bg_ranks.csv")
    games = read_official_csv(official_csv_path)

    if games:
        log.info(f"成功从官方CSV加载 {len(games)} 条记录")
    else:
        # 方案二：网页爬取
        log.info("官方CSV不可用，切换到网页爬取方案...")
        games = scrape_top_list()

    if not games:
        log.error("未能获取任何数据，程序退出")
        return

    save_to_csv(games)
    log.info("=" * 50)
    log.info(f"任务完成，共输出 {len(games)} 条记录")
    log.info("=" * 50)


if __name__ == "__main__":
    main()