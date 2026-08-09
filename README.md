# Pongfi Skills

A growing collection of practical Agent Skills by **Pongfi**.

当前首个公开 Skill：**Pongfi Research** —— 一个面向任意赛道、任意公开社交平台的研究 Skill，用真实公开数据完成趋势发现、竞品分析、爆款拆解、评论需求挖掘、内容空白识别与选题生成。

> This project is independent and is not affiliated with TikHub or any social platform. TikHub is used as an optional/primary public social-data infrastructure provider.

## Skills

| Skill | ID | Purpose |
|---|---|---|
| Pongfi Research | `pongfi-research` | Cross-platform, cross-niche social research and content intelligence |

## Install

With the Agent Skills CLI after this repository is published:

```bash
npx -y skills@latest add <YOUR_GITHUB_USERNAME>/pongfi-skills --skill pongfi-research
```

Or copy the folder directly into your agent's Skills directory:

```text
skills/pongfi-research/
```

## Pongfi Research — What it does

Pongfi Research is designed for **all niches**, not just AI. You can use the same Skill to study beauty, cars, photography, travel, fitness, games, luxury, education, local business, consumer electronics, B2B, creators, products, brands, or any other topic with public social data.

Core workflows:

- niche and sub-niche discovery
- recent trend scanning
- competitor / creator discovery
- account performance auditing
- viral-post breakdown
- comment and audience-demand mining
- content saturation and content-gap detection
- cross-platform comparison
- brand / product intelligence
- evidence-backed content opportunity scoring
- data-driven content idea generation

## Data access

Pongfi Research can use TikHub's hosted MCP servers. TikHub currently documents dedicated MCP servers for major platforms including Douyin, TikTok, Xiaohongshu, Instagram, YouTube, X/Twitter, Weibo, Bilibili, Reddit, Kuaishou, Zhihu, WeChat, LinkedIn, Threads and others.

Set your key locally:

```bash
export TIKHUB_API_KEY="YOUR_API_KEY"
```

Never commit a real API key to GitHub.

## Quick start

```bash
cd skills/pongfi-research
python3 scripts/tikhub_mcp.py health
python3 scripts/tikhub_mcp.py platforms
python3 scripts/tikhub_mcp.py discover --platform douyin --query "search video keyword"
```

Example prompt:

```text
Use pongfi-research.
Research the skincare niche on Douyin and Xiaohongshu for the last 30 days.
Find emerging subtopics, strong competitor accounts, unusually high-performing posts,
repeated audience questions and underserved content opportunities.
Start with a small sample and show the estimated request volume before scaling up.
```

## Repository structure

```text
pongfi-skills/
├── README.md
├── LICENSE
├── CHANGELOG.md
├── CONTRIBUTING.md
├── SECURITY.md
├── .gitignore
├── .github/workflows/test.yml
└── skills/
    └── pongfi-research/
        ├── SKILL.md
        ├── README.md
        ├── THIRD_PARTY_NOTICES.md
        ├── scripts/
        ├── references/
        ├── templates/
        └── tests/
```

## License

MIT. See [LICENSE](LICENSE).

## Publish your fork/account copy

If you have GitHub CLI authenticated locally, this repository includes a one-command publisher:

```bash
bash scripts/publish_to_github.sh
```

It creates/updates `pongfi-skills`, pushes the `v1.0.0` tag and creates the GitHub release.
