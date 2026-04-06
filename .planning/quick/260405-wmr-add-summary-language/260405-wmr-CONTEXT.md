# Quick Task 260405-wmr: 添加一个摘要语言设置，默认为中文 - Context

**Gathered:** 2026-04-05
**Status:** Ready for planning

<domain>
## Task Boundary

添加一个摘要语言设置，默认为中文

</domain>

<decisions>
## Implementation Decisions

### 语言配置方式
- 支持环境变量和 CLI 参数两种方式
- 环境变量：在 .env 中添加 `SUMMARY_LANGUAGE=zh` 作为默认值
- CLI 参数：digest 命令添加 `--language` 选项，可覆盖环境变量
- 与现有 LLM 配置模式保持一致

### 语言应用范围
- 仅影响 LLM 生成的摘要内容
- Markdown 结构（标题、字段名、Cost Summary 等）保持英文
- 不做完全本地化，保持输出格式的一致性

### Prompt 设计
- 在 system prompt 中直接指定语言
- 根据配置动态修改 SUMMARY_SYSTEM_PROMPT
- 示例：`Write a concise 1-2 sentence summary in Chinese.` 或 `...in English.`

### Claude's Discretion
- 默认语言为中文（zh）
- 支持的语言代码：zh（中文）、en（英文）
- 配置验证和错误处理

</decisions>

<specifics>
## Specific Ideas

- 在 `src/config.py` 的 `LLMConfig` 中添加 `summary_language` 字段
- 在 `src/cli.py` 的 `digest` 命令中添加 `--language` 选项
- 修改 `src/llm/client.py` 中的 prompt 生成逻辑，根据语言配置动态构建 system prompt
- 更新 `.env` 示例文件，添加 `SUMMARY_LANGUAGE=zh` 配置项
- 更新 README.md，说明语言配置选项

</specifics>

<canonical_refs>
## Canonical References

No external specs — requirements fully captured in decisions above

</canonical_refs>
