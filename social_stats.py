#!/usr/bin/env python3
"""
社交媒体账号数据采集工具
支持：抖音 Douyin / 小红书 Xiaohongshu

输入：用户主页链接 或 账号ID
输出：JSON 文件（账号信息 + 作品互动数据）

用法：
  export TIKHUB_API_KEY="your_key"
  python3 social_stats.py <链接或ID> [选项]

示例：
  # 抖音
  python3 social_stats.py https://www.douyin.com/user/MS4wLjAB...
  python3 social_stats.py rmrbxmt
  python3 social_stats.py rmrbxmt -p 5 -o result.json

  # 小红书
  python3 social_stats.py https://www.xiaohongshu.com/user/profile/5c34ac410000000007011e7c
  python3 social_stats.py 5c34ac410000000007011e7c -p 3
"""

import os
import sys
import re
import json
import time
import argparse
from datetime import datetime
from tikhub import TikHub, TikHubHTTPError, TikHubRateLimitError

# ============================================================
# 配置
# ============================================================
API_KEY = os.environ.get("TIKHUB_API_KEY", "")
BASE_URL = "https://api.tikhub.dev"

# 输出字段定义（确保三大指标：点赞、观看、评论）
OUTPUT_SCHEMA = {
    "platform": "",
    "query_time": "",
    "input_url": "",
    "account": {
        "nickname": "",       # 昵称
        "id": "",             # 抖音号/小红书号
        "bio": "",            # 简介
        "followers": 0,       # 粉丝数
        "following": 0,       # 关注数
        "post_count": 0,      # 作品数
        "total_likes": 0,     # 累计获赞
    },
    "posts": [{
        "id": "",             # 作品ID
        "title": "",          # 标题
        "create_time": 0,     # 发布时间戳
        "likes": 0,           # ❤️ 点赞数
        "comments": 0,        # 💬 评论数
        "views": 0,           # ▶️ 播放/观看数
        "shares": 0,          # 🔗 分享数
        "collects": 0,        # ⭐ 收藏数
    }],
    "summary": {
        "posts_fetched": 0,   # 获取到的作品数
        "total_likes": 0,     # 总点赞
        "total_comments": 0,  # 总评论
        "total_views": 0,     # 总播放
    },
}


# ============================================================
# 工具函数
# ============================================================

def fmt(n) -> str:
    """数字格式化"""
    if n is None: return "N/A"
    n = int(n)
    if n >= 1_0000_0000: return f"{n/1_0000_0000:.1f}亿"
    if n >= 10000: return f"{n/10000:.1f}万"
    return str(n)


def parse_input(url_or_id: str):
    """
    解析输入，返回 (platform, identifier_type, identifier_value)
    """
    url_or_id = url_or_id.strip()

    # 小红书链接
    m = re.search(r"xiaohongshu\.com/user/profile/([a-zA-Z0-9]+)", url_or_id)
    if m:
        return ("xhs", m.group(1), url_or_id)

    # 抖音链接
    m = re.search(r"douyin\.com/user/([a-zA-Z0-9_-]+)", url_or_id)
    if m:
        val = m.group(1)
        if val.startswith("MS4w"):
            return ("douyin", val, url_or_id)
        return ("douyin", val, url_or_id)

    # 纯 ID：根据格式判断
    if re.match(r"^MS4w", url_or_id):
        return ("douyin", url_or_id, url_or_id)
    if re.match(r"^[a-f0-9]{24,}$", url_or_id):
        return ("xhs", url_or_id, url_or_id)
    if re.match(r"^[a-zA-Z0-9_-]+$", url_or_id):
        return ("douyin", url_or_id, url_or_id)

    return (None, None, url_or_id)


def safe_call(fn, retries=2, **kwargs):
    """安全调用 API，自动重试"""
    for attempt in range(retries + 1):
        try:
            return fn(**kwargs)
        except TikHubRateLimitError:
            wait = (attempt + 1) * 5
            print(f"  ⚠️ 频率限制，等待 {wait}s...")
            time.sleep(wait)
        except TikHubHTTPError as e:
            status = getattr(e, "status_code", 0)
            if status in (500, 502, 503) and attempt < retries:
                time.sleep(3)
                continue
            print(f"  ❌ HTTP {status}: {e}")
            return None
        except Exception as e:
            if attempt < retries:
                time.sleep(2)
                continue
            print(f"  ❌ 错误 ({type(e).__name__}): {e}")
            return None
    return None


# ============================================================
# 抖音
# ============================================================

def fetch_douyin(client: TikHub, identifier: str, input_url: str, max_pages: int) -> dict:
    """
    完整拉取抖音账号数据
    - identifier: unique_id 或 sec_user_id
    """
    print(f"\n{'='*60}")
    print(f"🎵 抖音数据采集")
    print(f"{'='*60}")

    # Step 1: 获取用户信息
    print(f"\n[1/3] 获取用户信息...")
    is_sec_uid = identifier.startswith("MS4w")

    if is_sec_uid:
        r = safe_call(client.douyin_web.handler_user_profile, sec_user_id=identifier)
        if not r or r.get("code") != 200:
            # 降级到 app_v3
            r = safe_call(client.douyin_app_v3.handler_user_profile, sec_user_id=identifier)
            user_data = r.get("data", {}) if r else {}
            user = user_data.get("user", user_data)
        else:
            user_data = r.get("data", {})
            user = user_data.get("user", user_data)
    else:
        r = safe_call(client.douyin_web.handler_user_profile_v2, unique_id=identifier)
        if not r or r.get("code") != 200:
            print("❌ 获取用户信息失败")
            return None
        user_data = r.get("data", {})
        user = user_data.get("user_info", user_data)

    if not user:
        print("❌ 用户数据为空")
        return None

    nickname = user.get("nickname", "未知")
    unique_id = user.get("unique_id", identifier)
    sec_uid = user.get("sec_uid", identifier if is_sec_uid else "")
    followers = user.get("mplatform_followers_count", user.get("follower_count", 0))
    following = user.get("following_count", 0)
    post_count = user.get("aweme_count", 0)
    total_likes = int(user.get("total_favorited", 0))
    signature = (user.get("signature", "") or "")[:200]

    print(f"  ✅ {nickname} (@{unique_id})")
    print(f"  粉丝={fmt(followers)}  关注={following}  作品={post_count}  累计获赞={fmt(total_likes)}")

    # Step 2: 获取作品列表（含点赞、评论、分享）
    print(f"\n[2/3] 获取作品列表...")
    posts = []
    cursor = 0
    page = 0

    while page < max_pages:
        page += 1
        r = safe_call(client.douyin_web.fetch_user_post_videos,
                       sec_user_id=sec_uid, max_cursor=cursor, count=20)
        if not r or r.get("code") != 200:
            break

        data = r.get("data", {})
        aweme_list = data.get("aweme_list", [])
        for v in aweme_list:
            s = v.get("statistics", {})
            posts.append({
                "id": v.get("aweme_id", ""),
                "title": v.get("desc", ""),
                "create_time": v.get("create_time", 0),
                "likes": s.get("digg_count", 0),
                "comments": s.get("comment_count", 0),
                "views": 0,       # 待 step 3 填充
                "shares": s.get("share_count", 0),
                "collects": s.get("collect_count", 0),
            })

        has_more = data.get("has_more", 0)
        if not has_more:
            break
        cursor = data.get("max_cursor", 0)

    print(f"  ✅ 获取 {len(posts)} 条作品")

    # Step 3: 批量获取播放量
    if posts:
        print(f"\n[3/3] 获取播放量...")
        # 批量请求：每 20 个 ID 一组
        batch_size = 20
        for i in range(0, len(posts), batch_size):
            batch = posts[i:i + batch_size]
            ids = ",".join(p["id"] for p in batch if p["id"])
            if not ids:
                continue
            r = safe_call(client.douyin_app_v3.fetch_multi_video_statistics, aweme_ids=ids)
            if not r or r.get("code") != 200:
                continue
            stats_list = r.get("data", {}).get("statistics_list", [])
            # 按 aweme_id 回填播放量
            stat_map = {s["aweme_id"]: s.get("play_count", 0) for s in stats_list}
            for p in batch:
                play = stat_map.get(p["id"], 0)
                p["views"] = play or 0

        filled = sum(1 for p in posts if p["views"] > 0)
        print(f"  ✅ 播放量填充: {filled}/{len(posts)} 条")

    # 汇总
    total_l = sum(p["likes"] for p in posts)
    total_c = sum(p["comments"] for p in posts)
    total_v = sum(p["views"] for p in posts)

    # 打印
    print(f"\n─── 作品数据明细 ───")
    for i, p in enumerate(posts):
        print(f"  [{i+1}] {p['title'][:55]}")
        print(f"       ❤️点赞:{fmt(p['likes']):>8}  💬评论:{fmt(p['comments']):>8}  ▶️播放:{fmt(p['views']):>8}")

    print(f"\n─── 汇总 ───")
    print(f"  作品数: {len(posts)}")
    print(f"  总点赞: {fmt(total_l)}  总评论: {fmt(total_c)}  总播放: {fmt(total_v)}")

    return {
        "platform": "douyin",
        "query_time": datetime.now().isoformat(),
        "input_url": input_url,
        "account": {
            "nickname": nickname,
            "id": unique_id,
            "sec_uid": sec_uid,
            "bio": signature,
            "verified": user.get("enterprise_verify_reason", user.get("custom_verify", "")),
            "followers": followers,
            "following": following,
            "post_count": post_count,
            "total_likes": total_likes,
        },
        "posts": posts,
        "summary": {
            "posts_fetched": len(posts),
            "total_likes": total_l,
            "total_comments": total_c,
            "total_views": total_v,
        },
    }


# ============================================================
# 小红书
# ============================================================

def fetch_xhs(client: TikHub, user_id: str, input_url: str, max_pages: int) -> dict:
    """
    完整拉取小红书账号数据
    """
    print(f"\n{'='*60}")
    print(f"📕 小红书数据采集")
    print(f"{'='*60}")

    # Step 1: 获取用户信息
    print(f"\n[1/2] 获取用户信息...")
    r = safe_call(client.xiaohongshu_app.get_user_info, user_id=user_id)
    if not r or r.get("code") != 200:
        print("❌ 获取用户信息失败")
        return None

    dd = r.get("data", {}).get("data", r.get("data", {}))
    nickname = dd.get("nickname", "未知")
    red_id = dd.get("red_id", "")
    fans = dd.get("fans", 0)
    follows = dd.get("follows", 0)
    liked = dd.get("liked", 0)
    collected = dd.get("collected", 0)
    desc = (dd.get("desc", "") or "")[:200]
    note_stat = dd.get("note_num_stat", {})
    posted_count = note_stat.get("posted", "?")

    print(f"  ✅ {nickname} (小红书号: {red_id})")
    print(f"  粉丝={fmt(fans)}  关注={follows}  笔记={posted_count}")
    print(f"  累计获赞={fmt(liked)}  累计收藏={fmt(collected)}")

    # Step 2: 获取笔记列表（优先 App V2，兼容 App V1）
    print(f"\n[2/2] 获取笔记列表...")
    posts = []
    cursor = ""
    page = 0
    use_v2 = True  # App V2 更稳定，覆盖更多账号

    while page < max_pages:
        page += 1
        # App V2: get_user_posted_notes, App V1: get_user_notes
        if use_v2:
            r = safe_call(client.xiaohongshu_app_v2.get_user_posted_notes,
                          user_id=user_id, cursor=cursor)
        else:
            r = safe_call(client.xiaohongshu_app.get_user_notes,
                          user_id=user_id, cursor=cursor)

        # V1 失败自动切 V2
        if not r or r.get("code") != 200:
            if use_v2:
                use_v2 = False
                r = safe_call(client.xiaohongshu_app.get_user_notes,
                              user_id=user_id, cursor=cursor)
            if not r or r.get("code") != 200:
                break

        inner_data = r.get("data", {}).get("data", r.get("data", {}))
        notes = inner_data.get("notes", [])
        for n in notes:
            posts.append({
                "id": n.get("id", ""),
                "title": n.get("display_title", ""),
                "create_time": n.get("create_time", 0),
                "type": n.get("type", ""),
                "likes": n.get("likes", 0),
                "comments": n.get("comments_count", 0),
                "views": n.get("view_count", 0),
                "shares": n.get("share_count", 0),
                "collects": n.get("collected_count", 0),
            })

        has_more = inner_data.get("has_more", True)
        if not has_more or not notes:
            break
        cursor = notes[-1].get("cursor", "") if notes else ""

    print(f"  ✅ 获取 {len(posts)} 条笔记")

    # 汇总
    total_l = sum(p["likes"] for p in posts)
    total_c = sum(p["comments"] for p in posts)
    total_v = sum(p["views"] for p in posts)
    total_col = sum(p["collects"] for p in posts)

    # 打印
    print(f"\n─── 笔记数据明细 ───")
    for i, p in enumerate(posts):
        print(f"  [{i+1}] {p['title'][:55]}")
        print(f"       ❤️点赞:{fmt(p['likes']):>8}  💬评论:{fmt(p['comments']):>8}  ▶️观看:{fmt(p['views']):>8}  ⭐收藏:{fmt(p['collects']):>8}")

    print(f"\n─── 汇总 ───")
    print(f"  笔记数: {len(posts)}")
    print(f"  总点赞: {fmt(total_l)}  总评论: {fmt(total_c)}  总观看: {fmt(total_v)}  总收藏: {fmt(total_col)}")

    return {
        "platform": "xhs",
        "query_time": datetime.now().isoformat(),
        "input_url": input_url,
        "account": {
            "nickname": nickname,
            "id": red_id,
            "user_id": user_id,
            "bio": desc,
            "followers": fans,
            "following": follows,
            "post_count": posted_count,
            "total_likes": liked,
            "total_collected": collected,
        },
        "posts": posts,
        "summary": {
            "posts_fetched": len(posts),
            "total_likes": total_l,
            "total_comments": total_c,
            "total_views": total_v,
            "total_collects": total_col,
        },
    }


# ============================================================
# 主入口
# ============================================================

def main():
    parser = argparse.ArgumentParser(
        description="社交媒体账号数据采集 — 支持抖音 & 小红书",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python3 social_stats.py rmrbxmt
  python3 social_stats.py https://www.xiaohongshu.com/user/profile/5c34ac...
  python3 social_stats.py rmrbxmt -p 5 -o douyin_result.json
        """
    )
    parser.add_argument("input", help="用户主页链接 或 账号ID")
    parser.add_argument("-p", "--pages", type=int, default=3,
                        help="拉取页数，每页约20条（默认3页）")
    parser.add_argument("-o", "--output", help="输出JSON文件路径（默认自动生成）")
    parser.add_argument("--xhs", action="store_true", help="强制以小红书方式处理")
    parser.add_argument("--dy", action="store_true", help="强制以抖音方式处理")
    args = parser.parse_args()

    # 解析输入
    if args.xhs:
        platform, identifier, input_url = "xhs", args.input, args.input
    elif args.dy:
        platform, identifier, input_url = "douyin", args.input, args.input
    else:
        platform, identifier, input_url = parse_input(args.input)

    if not platform:
        print(f"❌ 无法识别输入: {args.input}")
        print("  支持: 抖音号 / douyin.com/user/ 链接 / 小红书user_id / xiaohongshu.com/user/profile/ 链接")
        sys.exit(1)

    # 检查 API Key
    if not API_KEY:
        print("❌ 请设置环境变量: export TIKHUB_API_KEY='your_key'")
        sys.exit(1)

    client = TikHub(base_url=BASE_URL, api_key=API_KEY)

    # 拉取数据
    start_time = time.time()
    if platform == "douyin":
        result = fetch_douyin(client, identifier, input_url, args.pages)
    else:
        result = fetch_xhs(client, identifier, input_url, args.pages)

    if result is None:
        print("\n❌ 采集失败")
        sys.exit(1)

    elapsed = time.time() - start_time

    # 验证必填字段
    missing = []
    for p in result["posts"]:
        if p["likes"] is None: missing.append("likes")
        if p["comments"] is None: missing.append("comments")
    if missing:
        print(f"\n⚠️ 缺失字段: {set(missing)}")

    # 保存
    output_file = args.output
    if not output_file:
        acc_id = result["account"].get("id") or identifier
        output_file = f"output/{platform}_{acc_id}_{datetime.now():%Y%m%d_%H%M%S}.json"

    os.makedirs(os.path.dirname(output_file) or ".", exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(f"\n💾 已保存: {output_file}")
    print(f"⏱ 耗时: {elapsed:.1f}s")
    print("✅ 完成!")


if __name__ == "__main__":
    main()
