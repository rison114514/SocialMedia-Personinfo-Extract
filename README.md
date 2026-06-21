# Social Media Stats Collector

基于 [TikHub API](https://tikhub.io) 的社交媒体账号数据采集工具。

**输入**：抖音/小红书用户主页链接  
**输出**：JSON 文件，包含账号信息 + 作品互动数据

## 支持的平台

| 平台 | 账号数据 | 作品数据 | 播放/观看数 |
|------|----------|----------|------------|
| 抖音 Douyin | 粉丝、关注、作品数、累计获赞 | 点赞、评论、分享、收藏 | ✅ 播放量 |
| 小红书 XHS | 粉丝、关注、笔记数、累计获赞 | 点赞、评论、收藏、分享 | ⚠️ 字段存在，平台不公开 |

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 获取 API Key

注册 [TikHub](https://tikhub.io) → 用户面板 → API Keys → 创建 Key

### 3. 运行

```bash
export TIKHUB_API_KEY="your_api_key"

# 抖音 — 支持链接/抖音号/sec_uid
python3 social_stats.py rmrbxmt
python3 social_stats.py https://www.douyin.com/user/MS4wLjAB...
python3 social_stats.py rmrbxmt -p 5 -o result.json

# 小红书 — 支持链接/user_id
python3 social_stats.py https://www.xiaohongshu.com/user/profile/5c34ac410000000007011e7c
python3 social_stats.py 5c34ac410000000007011e7c -p 3
```

## 参数说明

```
python3 social_stats.py <链接或ID> [选项]

位置参数:
  input        用户主页链接 或 账号ID

可选参数:
  -p, --pages  拉取页数，每页约20条（默认3页）
  -o, --output  输出JSON文件路径（默认自动生成到 output/ 目录）
  --xhs         强制以小红书方式处理
  --dy          强制以抖音方式处理
```

## 输出 JSON 结构

```json
{
  "platform": "douyin",
  "query_time": "2026-06-20T18:00:00",
  "input_url": "rmrbxmt",
  "account": {
    "nickname": "人民日报",
    "id": "rmrbxmt",
    "bio": "参与、沟通、记录时代。",
    "followers": 201625000,
    "following": 30,
    "post_count": 11079,
    "total_likes": 18265346377
  },
  "posts": [{
    "id": "7650882641327099163",
    "title": "一场拉满悬念的较量！...",
    "create_time": 1781359944,
    "likes": 1903293,
    "comments": 111,
    "views": 82165585,
    "shares": 102250,
    "collects": 45469
  }],
  "summary": {
    "posts_fetched": 20,
    "total_likes": 12769000,
    "total_comments": 2423,
    "total_views": 740000000
  }
}
```

## 计价

| 端点 | 单价 |
|------|------|
| 抖音-用户信息 | $0.001/次 |
| 抖音-作品列表 | $0.001/次 |
| 抖音-播放量统计 | $0.025/次（批量） |
| 小红书-用户信息 | $0.01/次 |
| 小红书-笔记列表 | $0.01/次 |

**典型费用**：查一个抖音号（3页）约 $0.027，一个小红书号（3页）约 $0.04。
