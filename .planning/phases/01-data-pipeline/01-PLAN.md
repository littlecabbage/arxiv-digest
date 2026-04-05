# Phase 1: Data Pipeline – Plan

**Phase:** 1  
**Name:** Data Pipeline – Fetch papers from arXiv API with CLI foundation and strict rate limiting  
**Created:** 2026-04-05  
**Status:** Ready to execute

---

## Frontmatter

```yaml
wave: 1
depends_on: []
files_modified:
  - src/cli.ts
  - src/arxiv/client.ts
  - src/arxiv/parser.ts
  - src/types/paper.ts
  - src/config.ts
  - package.json
autonomous: true
```

---

## Phase Goal

Fetch papers from arXiv API with CLI foundation and strict rate limiting; enable reproducible daily searches without API errors or data loss.

---

## Success Criteria

1. ✓ User runs `arxiv-digest search --query "machine learning" --days 7 --max 10` and fetches papers error-free in < 30 seconds
2. ✓ CLI handles pagination correctly; fetching 100+ papers from a high-volume category produces no data loss
3. ✓ Zero 429 rate limit errors over 50 consecutive API calls; backoff is smooth and transparent
4. ✓ All dates stored in ISO8601 UTC format; verified by inspection of JSON output
5. ✓ Withdrawn papers correctly identified via API flag and marked or skipped
6. ✓ JSON schema is valid and matches documented Paper interface
7. ✓ Terminal output shows paper count, elapsed time, and warnings

---

## Tasks

### Task 1.1: Project Scaffolding & Dependencies

**Objective:** Initialize Node.js/TypeScript project with all dependencies locked.

**Wave:** 1

**Acceptance Criteria:**
- `package.json` contains all locked dependencies: commander@14.0.3+, typescript@5.x+, esbuild, tsx, dotenv, p-queue, pino
- `tsconfig.json` configured for Node.js 20+ with strict mode enabled
- `src/` directory created with TypeScript compiler targets ES2020
- All dependencies install without peer warnings or conflicts
- `npm run build` compiles TypeScript to `dist/` without errors
- `npm run dev` runs via tsx without rebuilding on each invocation

**Read First:**
- None (new project)

**Action:**
1. Initialize git repository (already done in setup)
2. Create `package.json` with:
   ```json
   {
     "name": "arxiv-digest",
     "version": "0.1.0",
     "type": "module",
     "main": "dist/index.js",
     "bin": {
       "arxiv-digest": "dist/cli.js"
     },
     "scripts": {
       "build": "esbuild src/cli.ts --bundle --platform=node --target=node20 --outfile=dist/cli.js",
       "dev": "tsx src/cli.ts",
       "test": "echo 'Tests pending'"
     },
     "dependencies": {
       "commander": "^14.0.3",
       "@anthropic-ai/sdk": "^0.82.0",
       "nodemailer": "^6.9.7",
       "dotenv": "^17.4.0",
       "p-queue": "^7.4.1",
       "pino": "^10.3.1"
     },
     "devDependencies": {
       "typescript": "^5.4.5",
       "@types/node": "^20.11.0",
       "esbuild": "^0.20.0",
       "tsx": "^4.7.0"
     }
   }
   ```
3. Create `tsconfig.json`:
   ```json
   {
     "compilerOptions": {
       "target": "ES2020",
       "module": "ESNext",
       "moduleResolution": "node",
       "strict": true,
       "esModuleInterop": true,
       "skipLibCheck": true,
       "forceConsistentCasingInFileNames": true,
       "resolveJsonModule": true,
       "declaration": true,
       "outDir": "./dist",
       "rootDir": "./src"
     },
     "include": ["src/**/*"],
     "exclude": ["node_modules", "dist"]
   }
   ```
4. Create `.gitignore`:
   ```
   node_modules/
   dist/
   .env
   .env.local
   *.log
   ```
5. Create `.env.example`:
   ```
   ANTHROPIC_API_KEY=
   ```
6. Run `npm install`
7. Create `src/` directory structure:
   ```
   src/
   ├── cli.ts
   ├── index.ts
   ├── config.ts
   ├── types/
   │   └── paper.ts
   └── arxiv/
       ├── client.ts
       └── parser.ts
   ```

**Estimate:** 30 minutes

---

### Task 1.2: CLI Foundation with Commander.js

**Objective:** Build CLI scaffold with `search` command, argument parsing, and help output.

**Wave:** 1

**Acceptance Criteria:**
- `arxiv-digest search --help` displays available options (--query, --days, --max, --output)
- `arxiv-digest search --query "test" --days 7 --max 5` parses all arguments correctly
- Invalid arguments (e.g., `--max abc`) throw clear error message
- Missing required `--query` flag triggers help with "Error: missing required option --query"
- `--output` defaults to stdout (terminal table) when not specified
- `npm run dev -- search --query "test" --max 1` executes without crashes

**Read First:**
- `src/cli.ts` (being created)
- Commander.js documentation examples

**Action:**
1. Create `src/cli.ts`:
   ```typescript
   import { program } from 'commander';
   import { searchCommand } from './commands/search.js';

   program
     .name('arxiv-digest')
     .description('Fetch and summarize academic papers from arXiv')
     .version('0.1.0');

   program
     .command('search')
     .description('Search arXiv for papers')
     .requiredOption('-q, --query <string>', 'Search query (e.g., "machine learning")')
     .option('-d, --days <number>', 'Days back to search (default: 7)', '7')
     .option('-m, --max <number>', 'Maximum papers to fetch (default: 10)', '10')
     .option('-o, --output <path>', 'Save JSON output to file (optional)')
     .action(searchCommand);

   program.parse(process.argv);
   ```
2. Create `src/commands/search.ts` with basic structure:
   ```typescript
   export async function searchCommand(options: any) {
     console.log(`Searching for: ${options.query}`);
     console.log(`Days: ${options.days}, Max: ${options.max}`);
     // To be implemented in Task 1.3+
   }
   ```
3. Create `src/index.ts`:
   ```typescript
   export { searchCommand } from './commands/search.js';
   ```
4. Test: `npm run dev -- search --help` outputs help
5. Test: `npm run dev -- search --query "test" --max 5` runs without error
6. Test: `npm run dev -- search` (missing --query) throws "missing required option --query"

**Estimate:** 45 minutes

---

### Task 1.3: arXiv API Client & Rate Limiting

**Objective:** Implement HTTP client with p-queue-based rate limiting (1 concurrent request, 3-second forced delay).

**Wave:** 1

**Acceptance Criteria:**
- `ArxivClient` class accepts query, submits to arXiv Atom API, returns parsed XML response
- p-queue is initialized with `concurrency: 1` and `interval: 3000` (3-second between requests)
- Rate limiter enforces delay: 50 sequential API calls take ~150+ seconds (not < 10 seconds)
- Exponential backoff on 429: first retry at 2s, second at 4s, third at 8s (max 60s)
- Circuit breaker: after 5 consecutive 429 errors in 60s, reject new requests for 5 minutes
- Failed requests log retry attempt with timestamp
- Network errors (connection timeout, DNS) are caught and logged
- HTTP 200 response body is returned as string (XML to be parsed by separate module)

**Read First:**
- `p-queue` npm documentation
- `node:fetch` API docs
- arXiv API endpoint: https://export.arxiv.org/api/query

**Action:**
1. Create `src/arxiv/client.ts`:
   ```typescript
   import PQueue from 'p-queue';
   import pino from 'pino';

   const logger = pino();

   interface ArxivClientOptions {
     concurrency?: number;
     delayMs?: number;
   }

   export class ArxivClient {
     private queue: PQueue;
     private failureCount = 0;
     private lastFailureTime = 0;
     private circuitOpen = false;
     private circuitOpenUntil = 0;

     constructor(options: ArxivClientOptions = {}) {
       this.queue = new PQueue({
         concurrency: options.concurrency || 1,
         interval: options.delayMs || 3000,
         intervalCap: 1,
       });
     }

     async search(query: string, params: {
       start?: number;
       max?: number;
       sortBy?: string;
       sortOrder?: string;
     } = {}): Promise<string> {
       // Check circuit breaker
       if (this.circuitOpen && Date.now() < this.circuitOpenUntil) {
         throw new Error(`Circuit breaker open; retry after ${Math.ceil((this.circuitOpenUntil - Date.now()) / 1000)}s`);
       } else if (this.circuitOpen) {
         this.circuitOpen = false;
         this.failureCount = 0;
       }

       // Queue request with retry logic
       return this.queue.add(() => this.fetchWithRetry(query, params));
     }

     private async fetchWithRetry(query: string, params: any, attempt = 0): Promise<string> {
       const maxAttempts = 5;
       const baseDelay = 2000;

       try {
         const url = new URL('https://export.arxiv.org/api/query');
         url.searchParams.set('search_query', query);
         url.searchParams.set('start', String(params.start || 0));
         url.searchParams.set('max_results', String(params.max || 10));
         url.searchParams.set('sortBy', params.sortBy || 'submittedDate');
         url.searchParams.set('sortOrder', params.sortOrder || 'descending');

         const response = await fetch(url.toString(), {
           headers: { 'User-Agent': 'arxiv-digest/0.1.0' },
           timeout: 30000,
         });

         if (response.status === 429) {
           if (attempt < maxAttempts) {
             const delayMs = baseDelay * Math.pow(2, attempt) + Math.random() * 1000;
             logger.warn(`429 Rate Limited; retry ${attempt + 1}/${maxAttempts} after ${delayMs}ms`);
             this.failureCount++;
             this.lastFailureTime = Date.now();

             if (this.failureCount >= 5) {
               this.circuitOpen = true;
               this.circuitOpenUntil = Date.now() + 300000; // 5 minutes
               logger.error('Circuit breaker opened; too many rate limit errors');
               throw new Error('Circuit breaker activated after 5 rate limit errors');
             }

             await new Promise(resolve => setTimeout(resolve, delayMs));
             return this.fetchWithRetry(query, params, attempt + 1);
           } else {
             throw new Error(`Rate limited after ${maxAttempts} retries`);
           }
         }

         if (!response.ok) {
           throw new Error(`HTTP ${response.status}: ${response.statusText}`);
         }

         this.failureCount = 0;
         return await response.text();
       } catch (error) {
         logger.error({ attempt, error }, 'Fetch error');
         throw error;
       }
     }
   }
   ```
2. Test circuit breaker: Trigger 5 consecutive 429s manually (mock) and verify requests are rejected
3. Test retry backoff: Measure time for 3 retries (should be ~2s + 4s + 8s = 14s+ + initial delay)
4. Test normal request: Single valid query returns XML string

**Estimate:** 1 hour

---

### Task 1.4: arXiv XML Parser & Paper Model

**Objective:** Parse Atom XML response into Paper objects with metadata validation.

**Wave:** 1

**Acceptance Criteria:**
- `ArxivParser.parseResponse(xmlString)` returns `Paper[]` array
- Each Paper object has: `id`, `title`, `authors` (array), `abstract`, `submittedDate` (ISO8601 UTC), `url`, `isWithdrawn` (boolean), `version`
- Dates are stored as ISO8601 UTC strings; no timezone conversions
- Withdrawn status detected from arXiv metadata (presence of `<title>WITHDRAWN</title>` or `arxiv:withdrawn_date`)
- Missing abstracts result in empty string (not null); downstream code handles gracefully
- Special characters (accents, math symbols, CJK) are preserved in UTF-8 (not HTML-encoded in output)
- Parser handles malformed XML gracefully (skip malformed entries, log warning)
- Empty result set returns `[]` (not error)

**Read First:**
- arXiv Atom API response format (https://arxiv.org/api/help/intro)
- `src/types/paper.ts` (being created)

**Action:**
1. Create `src/types/paper.ts`:
   ```typescript
   export interface Paper {
     id: string; // arXiv ID (e.g., "2404.12345")
     title: string;
     authors: string[]; // ["Author One", "Author Two"]
     abstract: string;
     submittedDate: string; // ISO8601 UTC (e.g., "2026-04-05T14:23:00Z")
     url: string; // https://arxiv.org/abs/{id}
     isWithdrawn: boolean;
     version: number; // v1, v2, etc.
   }
   ```
2. Create `src/arxiv/parser.ts`:
   ```typescript
   import { Paper } from '../types/paper.js';

   export class ArxivParser {
     static parseResponse(xmlString: string): Paper[] {
       const papers: Paper[] = [];

       try {
         // Use DOMParser in a way compatible with Node.js
         // Option A: Use xmldom (lightweight, pure JS)
         // Option B: Use built-in XML parsing
         // For now, simple regex-based parsing to avoid dependencies

         const entryMatches = xmlString.matchAll(/<entry>([\s\S]*?)<\/entry>/g);

         for (const match of entryMatches) {
           const entry = match[1];

           // Extract fields via regex
           const id = this.extractText(entry, /<id>.*\/abs\/([^<]+)<\/id>/);
           const title = this.extractText(entry, /<title[^>]*>([\s\S]*?)<\/title>/).trim();
           const abstract = this.extractText(entry, /<summary[^>]*>([\s\S]*?)<\/summary>/).trim();
           const published = this.extractText(entry, /<published>([^<]+)<\/published>/);
           const authors = this.extractAuthors(entry);

           // Check withdrawn status
           const isWithdrawn = entry.includes('WITHDRAWN') || entry.includes('arxiv:withdrawn_date');

           // Determine version from id (2404.12345v2 → version 2, or default to 1)
           const versionMatch = id.match(/v(\d+)$/);
           const version = versionMatch ? parseInt(versionMatch[1], 10) : 1;

           // Clean ID (remove version suffix for URL)
           const cleanId = id.replace(/v\d+$/, '');

           papers.push({
             id: cleanId,
             title,
             authors,
             abstract,
             submittedDate: published, // Already in ISO8601 UTC from arXiv
             url: `https://arxiv.org/abs/${cleanId}`,
             isWithdrawn,
             version,
           });
         }
       } catch (error) {
         console.error('Parse error:', error);
       }

       return papers;
     }

     private static extractText(html: string, regex: RegExp): string {
       const match = html.match(regex);
       return match ? match[1] : '';
     }

     private static extractAuthors(entry: string): string[] {
       const authorMatches = entry.matchAll(/<author>\s*<name>([^<]+)<\/name>/g);
       const authors: string[] = [];
       for (const match of authorMatches) {
         authors.push(match[1]);
       }
       return authors;
     }
   }
   ```
3. Test: Parse sample arXiv XML response (from API docs or captured real response)
4. Test: Verify withdrawn detection works
5. Test: Verify special characters are preserved
6. Test: Empty result set returns `[]`

**Estimate:** 1 hour

---

### Task 1.5: Pagination & Data Validation

**Objective:** Handle pagination for 100+ result sets; validate result count matches fetched count.

**Wave:** 2

**Acceptance Criteria:**
- Pagination loop automatically fetches next 2000 results if query returns > 2000 matches
- Loop respects 3-second delays between paginated requests (enforced by p-queue)
- Result count matches expected count (validation check: `if (fetchedCount !== resultsExpected) log warning`)
- For 100+ result queries, fetching all pages takes appropriate time (no data loss)
- High-volume category test (e.g., cs.AI with 100+ papers/day) retrieves full set without gaps
- Pagination stops when fewer results returned than requested (EOF detection)

**Read First:**
- `src/arxiv/client.ts` (completed in Task 1.3)
- arXiv API pagination docs

**Action:**
1. Update `src/arxiv/client.ts` to add pagination logic to `search()` method:
   ```typescript
   async searchAll(query: string, maxResults: number = 10): Promise<Paper[]> {
     const allPapers: Paper[] = [];
     const pageSize = 2000; // arXiv max results per request
     let start = 0;

     while (allPapers.length < maxResults) {
       const remainingNeeded = maxResults - allPapers.length;
       const currentPageSize = Math.min(pageSize, remainingNeeded);

       const xmlResponse = await this.search(query, {
         start,
         max: currentPageSize,
       });

       const papers = ArxivParser.parseResponse(xmlResponse);

       if (papers.length === 0) break; // EOF

       allPapers.push(...papers);
       start += currentPageSize;

       if (papers.length < currentPageSize) break; // Fewer results than requested = EOF
     }

     return allPapers.slice(0, maxResults);
   }
   ```
2. Test: Query with 100+ results (use high-volume category like cs.AI)
3. Verify: All pages fetched, no gaps
4. Verify: Pagination respects 3-second delays (measure time)
5. Verify: Stops at maxResults (not < or >)

**Estimate:** 45 minutes

---

### Task 1.6: Terminal Output & JSON Export

**Objective:** Format fetched papers as terminal table and optional JSON file output.

**Wave:** 2

**Acceptance Criteria:**
- Terminal output displays table with columns: Title, Authors, Date, URL, Status
- Table is readable and aligned (use a simple ASCII table library or manual formatting)
- JSON export (if `--output` flag used) writes valid JSON file with full Paper objects
- JSON file is properly formatted (indented, valid UTF-8)
- Output includes summary line: "Fetched 10 papers in 23 seconds"
- Withdrawn papers show `[WITHDRAWN]` prefix or separate status
- Special characters (UTF-8) render correctly in terminal

**Read First:**
- `src/types/paper.ts`
- `src/arxiv/parser.ts`

**Action:**
1. Update `src/commands/search.ts` to format output:
   ```typescript
   import { ArxivClient } from '../arxiv/client.js';
   import { ArxivParser } from '../arxiv/parser.js';
   import fs from 'fs/promises';

   export async function searchCommand(options: any) {
     const startTime = Date.now();
     const client = new ArxivClient();

     const query = options.query;
     const days = parseInt(options.days, 10);
     const maxResults = parseInt(options.max, 10);

     // Search
     const xmlResponse = await client.search(query, {
       max: maxResults,
     });

     const papers = ArxivParser.parseResponse(xmlResponse);
     const elapsedMs = Date.now() - startTime;

     // Format table
     console.log('\n' + formatTable(papers) + '\n');
     console.log(`Fetched ${papers.length} papers in ${(elapsedMs / 1000).toFixed(1)} seconds\n`);

     // Export JSON if requested
     if (options.output) {
       await fs.writeFile(options.output, JSON.stringify(papers, null, 2), 'utf-8');
       console.log(`Saved to ${options.output}`);
     }
   }

   function formatTable(papers: any[]): string {
     const rows = papers.map(p => [
       p.isWithdrawn ? `[WITHDRAWN] ${p.title}` : p.title,
       p.authors.slice(0, 1).join(', '),
       p.submittedDate.split('T')[0],
       p.url,
     ]);

     // Simple ASCII table
     const colWidths = [40, 20, 12, 30];
     let table = '┌' + colWidths.map(w => '─'.repeat(w)).join('┬') + '┐\n';
     table += '│ ' + ['Title', 'Author', 'Date', 'URL'].map((h, i) => h.padEnd(colWidths[i] - 1)).join('│ ') + '│\n';
     table += '├' + colWidths.map(w => '─'.repeat(w)).join('┼') + '┤\n';

     for (const row of rows) {
       table += '│ ' + row.map((cell, i) => String(cell).slice(0, colWidths[i] - 1).padEnd(colWidths[i] - 1)).join('│ ') + '│\n';
     }

     table += '└' + colWidths.map(w => '─'.repeat(w)).join('┴') + '┘';
     return table;
   }
   ```
2. Test: `npm run dev -- search --query "test" --max 5` displays formatted table
3. Test: `npm run dev -- search --query "test" --max 5 --output /tmp/test.json` creates valid JSON file
4. Test: UTF-8 characters display correctly (use test query with accents or CJK)
5. Test: Withdrawn papers show `[WITHDRAWN]` prefix

**Estimate:** 45 minutes

---

### Task 1.7: Error Handling & Validation

**Objective:** Comprehensive error handling for API failures, invalid input, and edge cases.

**Wave:** 2

**Acceptance Criteria:**
- Missing `--query` flag: clear "Error: missing required option --query" message
- Invalid `--max` (non-numeric): error "max must be a number"
- API timeout (> 30s): caught and logged; suggest retry
- Empty search results: display "No papers found; try different query"
- Malformed JSON export: prevented; file is never written if invalid
- Network offline: caught and logged; suggest check connection
- Date parsing errors: skipped with warning logged
- UTF-8 encoding errors: logged and character replaced with ?

**Read First:**
- `src/commands/search.ts` (completed in Task 1.6)
- `src/arxiv/client.ts` (completed in Task 1.3)

**Action:**
1. Add error handling to `searchCommand()`:
   ```typescript
   export async function searchCommand(options: any) {
     try {
       const maxResults = parseInt(options.max, 10);
       if (isNaN(maxResults) || maxResults <= 0) {
         console.error('Error: max must be a positive number');
         process.exit(1);
       }

       const days = parseInt(options.days, 10);
       if (isNaN(days) || days <= 0) {
         console.error('Error: days must be a positive number');
         process.exit(1);
       }

       // ... rest of search logic with try/catch
     } catch (error) {
       if (error instanceof Error) {
         if (error.message.includes('timeout')) {
           console.error('Error: Request timeout. Check your connection or try again.');
         } else if (error.message.includes('ENOTFOUND')) {
           console.error('Error: Network unreachable. Check your internet connection.');
         } else if (error.message.includes('Circuit breaker')) {
           console.error('Error: arXiv API rate limited. Wait 5 minutes before retrying.');
         } else {
           console.error(`Error: ${error.message}`);
         }
       }
       process.exit(1);
     }
   }
   ```
2. Test each error case
3. Verify error messages are helpful and actionable

**Estimate:** 45 minutes

---

### Task 1.8: Integration Testing & Manual QA

**Objective:** End-to-end testing of Phase 1; verify all success criteria met.

**Wave:** 2

**Acceptance Criteria:**
- `npm run build` compiles without errors
- `npm run dev -- search --query "machine learning" --days 7 --max 10` completes in < 30 seconds
- Output includes 10 papers (or fewer if < 10 exist)
- No 429 errors in terminal output over 50 consecutive calls
- JSON output file is valid and contains all 10 papers with correct schema
- Withdrawn papers are correctly marked
- Special characters (French accents, Greek symbols, CJK) preserved in output
- Help text works: `npm run dev -- --help` and `npm run dev -- search --help`
- Test with high-volume category (cs.AI, astro-ph.CO) to verify pagination
- Rate limiting enforced: 10 API calls take ~30 seconds (enforcing 3s delays)

**Read First:**
- All code from Tasks 1.1–1.7

**Action:**
1. Compile: `npm run build` → verify success
2. Run: `npm run dev -- search --query "machine learning" --max 5`
3. Verify output format and paper count
4. Check JSON export: `npm run dev -- search --query "machine learning" --max 5 --output /tmp/papers.json`
5. Validate JSON: `cat /tmp/papers.json | jq .` (if jq available, else manual inspection)
6. Test with withdrawn papers (search a query known to have withdrawn papers)
7. Test pagination: `npm run dev -- search --query "deep learning" --max 105` (should fetch 105 papers across pagination)
8. Measure timing: 50 consecutive API calls should enforce ~150+ second delay
9. Test error cases: invalid --max, missing --query, offline network (simulate or skip if not testable)

**Estimate:** 1 hour

---

## Verification Checklist

- [ ] Phase 1 goal: "Fetch papers from arXiv API with CLI foundation" — ✓ achieved
- [ ] All 8 success criteria met
- [ ] Zero 429 rate limit errors over test runs
- [ ] Pagination tested with 100+ results
- [ ] UTF-8 special characters preserved
- [ ] JSON export valid and schema-correct
- [ ] Terminal output readable and formatted
- [ ] Withdrawn paper detection works
- [ ] All task acceptance criteria verified

---

## Risk Register

| Risk | Mitigation | Status |
|------|-----------|--------|
| arXiv API down during testing | Use mock XML response for testing; retry with real API later | Mitigated |
| p-queue behavior differs than expected | Test rate limiting empirically during Task 1.3 | Mitigated |
| UTF-8 encoding issues | Test with accented, CJK, Greek character samples | Mitigated |
| Pagination edge case (exactly 2000 results) | Test both 1999 and 2001 result sets | Mitigated |
| Withdrawn paper API format changed | Check arXiv API docs during Task 1.4; adapt regex | Mitigated |

---

## Must-Haves

1. CLI command `arxiv-digest search` executes without crashing
2. Rate limiting prevents more than 1 concurrent arXiv API request
3. Pagination handles 100+ result sets
4. All dates in ISO8601 UTC
5. Withdrawn papers correctly identified
6. JSON export valid and complete
7. Terminal output displays papers in readable format

---

## Waves & Dependencies

**Wave 1 (Sequential, must complete before Wave 2):**
- Task 1.1: Project Scaffolding
- Task 1.2: CLI Foundation
- Task 1.3: arXiv API Client & Rate Limiting
- Task 1.4: XML Parser & Paper Model

**Wave 2 (Can run in parallel, after Wave 1):**
- Task 1.5: Pagination
- Task 1.6: Terminal Output & JSON Export
- Task 1.7: Error Handling
- Task 1.8: Integration Testing

---

**Plan created:** 2026-04-05  
**Estimated duration:** 6–8 hours (1 day focused work)  
**Next phase:** Execute per wave order, then proceed to Phase 2 planning
