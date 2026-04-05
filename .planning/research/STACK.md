# Technology Stack: arXiv Paper Digest CLI

**Project:** arXiv paper digest CLI tool with LLM summarization and email delivery  
**Researched:** 2026-04-05  
**Confidence:** HIGH (for core stack), MEDIUM (for emerging alternatives)

## Recommended Stack

### Core CLI Framework

| Technology | Version | Purpose | Why |
|-----------|---------|---------|-----|
| **Commander.js** | 14.0.3+ | Command-line interface and argument parsing | Market leader with 500M weekly downloads. Zero dependencies, proven in production, minimal startup overhead (18ms on modern hardware). Handles subcommands, flags, options naturally. Requires Node.js 20+. Supported until May 2027. |
| **TypeScript** | 5.x+ | Type safety and DX | Prevents runtime errors in CLI arg handling. Strong ecosystem for Node.js CLIs. Compile-time verification of API client calls. |

### Build & Development

| Technology | Version | Purpose | Why |
|-----------|---------|---------|-----|
| **esbuild** | Latest | TypeScript compilation and bundling | 100x faster than tsc. Bundles CLI as single executable. Platform-specific optimization for Node.js targets. Essential for rapid development iteration. |
| **tsx** | Latest | TypeScript execution in development | Enables direct `tsx run.ts` without separate build step. ESM and CommonJS support. Watch mode for development. Faster than ts-node. |

### arXiv API Integration

| Technology | Version | Purpose | Why |
|-----------|---------|---------|-----|
| **node:fetch** (native) | Built-in (Node.js 18+) | HTTP requests to arXiv API | Native, no external dependency. Sufficient for simple REST queries. arXiv API returns Atom XML — requires minimal parsing. |
| **axios** | 1.7.7+ (optional) | Alternative HTTP client | Only if you need interceptors, retry logic, or complex request transformation. Otherwise, native fetch is better for CLI tools (reduce bundle size). |
| **arxiv-api** | Latest | Optional: Pre-built arXiv wrapper | Only use if you prefer an abstraction. npm package exists but arXiv API is simple enough to call directly with fetch. Trade-off: adds dependency vs. direct API calls. **Recommendation: Skip this, use native fetch.** |

### LLM Integration

| Technology | Version | Purpose | Why |
|-----------|---------|---------|-----|
| **@anthropic-ai/sdk** | 0.82.0+ | Anthropic Claude API access | Direct, official SDK. Solid TypeScript types. Simpler than abstraction layers if you only need one provider. ~0.3KB gzipped. Low overhead. |
| **Vercel AI SDK** | 6.0+ (alternative) | Multi-provider LLM abstraction | Use if you need OpenAI + Anthropic swappable. Unified `generateText()` API. Provider-agnostic. Adds ~50KB but enables switching providers with two lines of code. **Recommendation: Use this if you want flexibility; use direct Anthropic SDK if Claude is locked-in.** |

**Decision:** Start with `@anthropic-ai/sdk` for simplicity. Migrate to Vercel AI SDK if requirements demand multi-provider support later.

### Email Delivery

| Technology | Version | Purpose | Why |
|-----------|---------|---------|-----|
| **nodemailer** | 6.9.x+ | SMTP email sending | Battle-tested, zero runtime dependencies, works with any SMTP server (Gmail, AWS SES, self-hosted). Handles authentication, TLS, attachments. Community standard. |

### Configuration Management

| Technology | Version | Purpose | Why |
|-----------|---------|---------|-----|
| **dotenv** | 17.4.0+ | .env file parsing | Standard practice for CLI tools. Load API keys, email credentials, arXiv parameters from environment. **Dev only:** In production, use environment variables directly (no .env file). |
| **node:process.env** (native) | Built-in | Runtime environment variable access | All configuration ultimately reads from process.env. No abstraction layer needed. CLI flags override env vars. |

**Pattern:**
```typescript
// In dev: load .env early
import 'dotenv/config';

// At runtime: read with fallback
const API_KEY = process.env.ANTHROPIC_API_KEY ?? (() => {
  throw new Error('Missing ANTHROPIC_API_KEY');
})();
```

### Logging

| Technology | Version | Purpose | Why |
|-----------|---------|---------|-----|
| **pino** | 10.3.1+ | Structured logging | 5-10x faster than Winston. JSON structured output by default (easier parsing in production). Low overhead critical for CLI (fast startup). Supports log levels, piping to external services. |
| Alternative: **console** with formatting | Native | Minimal logging | If you only log errors/info to stdout/stderr, native console suffices. Faster startup, zero dependencies. |

**Recommendation:** Use Pino if you expect to integrate with log aggregation (ELK, Datadog, CloudWatch). Use console for simple tools.

### Markdown Generation

| Technology | Version | Purpose | Why |
|-----------|---------|---------|-----|
| **String templates** (native) | Built-in | Generate Markdown reports | For simple reports, native template literals beat abstraction. No dependencies. Markdown is just text. |
| **remark** | 15.0.1+ | Markdown AST manipulation | Use only if you need to parse existing Markdown, transform it, or generate complex structures. Otherwise overhead for simple generation. **Recommendation: Skip for simple digest reports. Use if doing heavy Markdown transformation.** |

### File I/O

| Technology | Version | Purpose | Why |
|-----------|---------|---------|-----|
| **node:fs/promises** | Built-in (Node.js 14.18+) | Async file operations | Modern, no dependencies. Async/await compatible. Standard pattern. Avoid fs.writeFileSync() (blocks event loop). |

**Pattern:**
```typescript
import { writeFile, readFile } from 'node:fs/promises';

await writeFile('digest.md', content, 'utf-8');
```

### Date/Time Handling

| Technology | Version | Purpose | Why |
|-----------|---------|---------|-----|
| **date-fns** | 3.x+ (if needed) | Date manipulation | Only if you need timezone support or complex date parsing. For simple timestamps, use native Date. |
| **native Date** | Built-in | Basic timestamps | Sufficient for arXiv dates and report timestamps. No dependency. |

## Installation

```bash
# Core
npm install commander typescript @anthropic-ai/sdk nodemailer

# Development
npm install -D tsx esbuild @types/node

# Configuration & logging
npm install dotenv pino

# Optional: multi-provider LLM
npm install ai @ai-sdk/anthropic @ai-sdk/openai

# Optional: Markdown generation
npm install remark remark-stringify

# Optional: date utilities
npm install date-fns
```

## Alternatives Considered

| Category | Recommended | Alternative | Why Not |
|----------|-------------|-------------|---------|
| CLI Framework | Commander | Yargs | Yargs has ~7 deps vs Commander's 0. For simple digest tool, overhead not justified. Commander is sufficient. |
| CLI Framework | Commander | Oclif | Oclif adds 30+ dependencies and 85ms startup time vs Commander's 18ms. Over-engineered for CLI tool. Better for plugin-heavy apps. |
| Build Tool | esbuild | tsc | tsc is 100x slower. esbuild compiles in subsecond for Node.js CLI. |
| Dev Executor | tsx | ts-node | ts-node slower for large projects. tsx built on esbuild is faster. |
| HTTP Client | native fetch | Axios | Axios adds dependency overhead. Native fetch is async/await native, no parsing needed for arXiv XML. |
| LLM SDK | Direct SDK (@anthropic-ai/sdk) | LangChain.js | LangChain adds chains, agents, memory management — all unused in simple digest tool. Direct SDK is faster, leaner. Use LangChain only if adding complex agent pipelines. |
| Email | Nodemailer | Resend | Resend is trendy but SaaS-dependent. Nodemailer flexible (any SMTP), production-proven, zero dependencies. |
| Logging | Pino | Winston | Pino 5-10x faster. Winston more configurable but overkill. For CLI: speed matters. |
| Logging | Pino | console | console is fine for simple tools. Use Pino if you need structured logs or integration with log services. |
| Markdown | Native strings | markdown-it | markdown-it parses HTML. For generation, just write strings. Only parse if transforming user input. |

## Configuration Strategy

### Environment Variables (Required at Runtime)

```env
# .env (dev only, never commit)
ANTHROPIC_API_KEY=sk-ant-...
OPENAI_API_KEY=sk-... (if multi-provider)
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASS=app-specific-password
DEFAULT_EMAIL_TO=recipient@example.com
```

### CLI Flags (Override env vars)

```bash
# Examples
npx arxiv-digest \
  --query "machine learning AND 2024" \
  --days 7 \
  --max-papers 5 \
  --output digest.md \
  --email recipient@example.com \
  --llm anthropic \  # or: openai (with Vercel AI SDK)
  --verbose
```

### Configuration Precedence

1. CLI flags (highest priority)
2. process.env variables (from dotenv in dev, from system in prod)
3. Defaults in code (lowest priority)

## Why This Stack

**Principles:**
- **Minimal dependencies:** CLI tools should start fast and have small footprints.
- **Proven production code:** Commander, Nodemailer, Pino are battle-tested.
- **Native over packages:** Use node:fs, node:fetch, native Date when they suffice.
- **Tight abstraction:** TypeScript + direct SDK calls over abstraction frameworks.
- **Composable:** Each tool does one thing well.

**Compared to 2024:**
- Fetch is now native (v18+) — no axios for simple tools.
- esbuild ecosystem matured — tsx is now preferred over ts-node.
- Vercel AI SDK v6 agent abstraction experimental — stick with direct SDKs for digest tool.
- Pino now standard for structured logging (Winston declining for CLI).

## Key Non-Dependencies

- **No bundler for distribution:** CLI tools are npm-delivered. No webpack/rollup needed.
- **No framework:** No Next.js, Express, or web framework overhead.
- **No ORM:** File I/O only (save reports to disk). No database.
- **No testing framework yet:** Can add Vitest later when test coverage becomes priority.

## Node.js Version Requirement

**Minimum:** Node.js 20.x (LTS)  
**Reason:** Commander requires 20+. Native fetch stable. Promise-based fs available. Good npm ecosystem.

## Next Steps

1. **Initialize:** `npm init -y && npm install` (see Installation above)
2. **Configure:** Create `.env` with API keys, `.gitignore` it
3. **Build:** `esbuild src/index.ts --platform=node --outfile=dist/cli.js`
4. **Dev:** `tsx src/index.ts --help`
5. **Package:** Add `"bin": {"arxiv-digest": "./dist/cli.js"}` to package.json for npm CLI distribution

## Sources

- [Commander.js npm](https://www.npmjs.com/package/commander)
- [Commander.js releases](https://github.com/tj/commander.js/releases)
- [Vercel AI SDK documentation](https://ai-sdk.dev/docs/introduction)
- [Anthropic SDK npm](https://www.npmjs.com/package/@anthropic-ai/sdk)
- [Nodemailer documentation](https://nodemailer.com/)
- [Pino npm](https://www.npmjs.com/package/pino)
- [dotenv npm](https://www.npmjs.com/package/dotenv)
- [esbuild documentation](https://esbuild.github.io/getting-started/)
- [tsx documentation](https://tsx.is/)
- [Node.js fs/promises API](https://nodejs.org/api/fs.html)
- [arXiv API documentation](https://info.arxiv.org/help/api/index.html)
- [CLI Framework Comparison: Commander vs Yargs vs Oclif](https://www.grizzlypeaksoftware.com/library/cli-framework-comparison-commander-vs-yargs-oclif-utxlf9v9)
- [Pino vs Winston: Choosing the Right Logger for Your Node.js Application](https://dev.to/wallacefreitas/pino-vs-winston-choosing-the-right-logger-for-your-nodejs-application-369n)
- [Fetch API vs Axios: Which One Should You Use in 2025?](https://dev.to/mechcloud_academy/fetch-api-vs-axios-which-one-should-you-use-in-2025-2c37)
- [remark documentation](https://remark.js.org/)
- [Node.js File System Promises Guide](https://dev.to/sovannaro/mastering-the-fspromises-module-in-nodejs-4210)
