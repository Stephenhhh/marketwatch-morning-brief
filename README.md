# MarketWatch 投资早报

每日自动从 MarketWatch Top Stories 抓取最重要的 5 条投资新闻，经 AI 智能选稿 + 翻译润色，推送高质量中文投资早报到邮箱。

## 功能特点

- **AI 智能选稿**：从 MarketWatch 全量文章中，基于市场影响力、覆盖面广度、投资者关注度三维评分，筛选当天最重要的 5 条新闻
- **专业翻译润色**：Gemini 模型两步处理（直译 → 润色重写），输出财新/华尔街见闻风格的地道中文早报
- **每日邮件推送**：北京时间 06:30 自动推送，包含速览要点 + 完整早报内容
- **零成本运行**：GitHub Actions + Gemini 免费层 + Gmail SMTP

## 部署步骤

### 1. Fork 本仓库

### 2. 配置 GitHub Secrets

在仓库 Settings → Secrets and variables → Actions 中添加：

| Secret | 说明 | 获取方式 |
|--------|------|---------|
| `SMTP_USER` | Gmail 地址 | — |
| `SMTP_PASS` | Gmail 应用专用密码（16 位） | Google 账户 → 安全 → 应用专用密码 |
| `MAIL_TO` | 收件邮箱 | — |
| `GEMINI_API_KEY` | Gemini API Key | [Google AI Studio](https://aistudio.google.com/apikey) |

### 3. 启用 Workflow 权限

Settings → Actions → General → Workflow permissions → **Read and write permissions**

### 4. 测试运行

- **Dry Run（不发邮件）**：Actions → Daily MarketWatch Brief → Run workflow → 勾选 dry_run
- **强制发送**：Actions → Run workflow → 勾选 force_send
- **正常运行**：每天 UTC 22:30（北京 06:30）自动触发

## 配置抄送

编辑 `cc_list.txt`，每行一个邮箱地址：

```
alice@example.com
bob@example.com
```

## 技术栈

- Python 3.12 / GitHub Actions
- MarketWatch RSS + feedparser
- Google Gemini 2.5 Flash
- Gmail SMTP
