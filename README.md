# arXiv Digest

arXiv 论文摘要生成工具 - 自动获取并使用 LLM 生成论文摘要。

## 功能

- **搜索 arXiv 论文**：按关键词搜索最新论文
- **LLM 摘要生成**：使用 OpenAI 兼容 API 自动生成论文摘要
- **Markdown 输出**：生成带有 frontmatter 和成本跟踪的 Markdown 文档
- **并发处理**：支持多篇论文并发摘要生成
- **成本控制**：内置预算限制和成本估算

## 安装

```bash
# 安装依赖
uv sync

# 激活虚拟环境（可选）
source .venv/bin/activate
```

安装后可以直接使用 `arxiv-digest` 命令（需激活虚拟环境），或使用 `uv run arxiv-digest`（无需激活）。

## 配置

复制 `.env` 文件并配置 LLM API：

```bash
# LLM API 密钥（必需）
LLM_API_KEY=your-api-key

# API 端点（可选，默认 OpenAI）
LLM_BASE_URL=https://api.openai.com/v1

# 模型名称（可选）
LLM_MODEL=gpt-4o-mini

# 单篇论文最大成本（可选，默认 $0.01）
LLM_MAX_COST_PER_PAPER=0.01

# 最大并发数（可选，默认 5）
LLM_MAX_CONCURRENT=5
```

## 使用

### 搜索论文

```bash
uv run arxiv-digest search --query "machine learning" --max 10
```

### 生成摘要

```bash
uv run arxiv-digest digest --query "machine learning" --max 5 --output digest.md
```

**参数：**
- `-q, --query`: 搜索关键词（必需）
- `-m, --max`: 最大论文数量（默认 5）
- `-o, --output`: 输出文件路径（可选，默认输出到终端）
- `--model`: 覆盖默认 LLM 模型（可选）

### 示例输出

```markdown
---
title: "arXiv Digest: machine learning"
date: 2026-04-05 15:20 UTC
papers: 1
total_cost_usd: 0.0005
total_tokens: 530
---

# arXiv Digest: machine learning

*Generated 2026-04-05 15:20 UTC*

## Paper Title

**Summary:** One or two sentence summary of the paper...

*Confidence: 90% | Tokens: 530 | Cost: $0.000457*

[arXiv](https://arxiv.org/abs/xxxx.xxxxx)

---

## Cost Summary

- Papers: 1
- Input tokens: 338
- Output tokens: 192
- **Total cost: $0.0005**
```

## 架构

- `src/arxiv/`: arXiv API 客户端和解析器
- `src/llm/`: LLM 客户端（OpenAI 兼容）
- `src/output/`: Markdown 格式化器
- `src/cli.py`: 命令行接口
- `src/config.py`: 配置管理

## 开发

```bash
# 运行测试
uv run pytest tests/ -v

# 查看帮助
uv run arxiv-digest --help
```

## 许可

MIT
