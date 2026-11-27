---
name: geo-check
description: GEO（生成式引擎优化 / AI 搜索可见度）体检。对任意网站项目做三层检查：AI 爬虫能否进来、页面能否被 AI 读懂和抽取、站点事实是否一致、AI 来源流量能否被归因；并可设计/分析 ChatGPT、Perplexity、Gemini、Google AI Overview/AI Mode、Claude 的品牌可见度抽测。会先自动识别当前项目的框架、部署平台、线上域名、多语言、价格事实位置、埋点方式，再按项目调整检查项。用户说「GEO 检查 / GEO 体检 / AI 搜索可见度 / 为什么 ChatGPT 不推荐我们 / AI 爬虫有没有被拦 / llms.txt 有没有用 / 查一下 AI 引用 / AI 流量归因」时使用。改写或新建页面的写法指导用 geo-guide。
---

# GEO 体检（geo-check）

目标：用可复现的证据回答四个问题——**AI 进得来吗？读得懂吗？说得对吗？算得清吗？**
写法与改造建议交给 `geo-guide`；页面架构问题（该不该拆页/合并、关键词归属哪个 URL、内链缺口）交给 `tool-site-seo-clusters` 或 `directory-site-seo`；本 skill 只负责查、给证据、排优先级。

## 第 0 步：项目画像（每次都做，决定后面查什么）

```bash
python3 ~/.claude/skills/geo-check/scripts/project_profile.py <repo-root>
```

输出框架、部署、线上域名候选、robots/sitemap/llms.txt 来源、JSON-LD 位置与类型、多语言、分析工具、UTM/归因代码、AI referrer / AI 爬虫处理、价格事实所在文件、对比页、内容源。据此：

- **线上域名**：候选不唯一或没识别到 → 问用户，不要猜。
- **部署平台决定拦截点**：
  - Cloudflare（wrangler / 代理）→ 重点查 Bot Fight Mode、"Block AI bots"、AI Crawl Control、WAF 自定义规则、Turnstile；robots.txt 可能被 Cloudflare 托管覆盖。
  - Vercel → Firewall / Attack Challenge Mode / Bot Protection。
  - Netlify / 自建 → 边缘规则、nginx、限流。
- **多宿主**（如 Next.js + Workers 双实现）→ robots/sitemap/llms 可能有两份源码，线上以实际响应为准，并核对两份是否一致。
- **不是网站项目**（库、后端服务）→ 告诉用户本 skill 不适用。

画像结果在对话里简短复述（5–8 行）即可，不要整段贴。

## 第 1 步：线上体检（脚本）

```bash
python3 ~/.claude/skills/geo-check/scripts/page_audit.py --site https://<线上域名> --limit 8
python3 ~/.claude/skills/geo-check/scripts/page_audit.py <URL> [<URL> ...]   # 指定页面
```

- 用浏览器 UA + 9 个 AI/搜索爬虫 UA 抓取，看无 JS 的原始 HTML（多数非 Google AI 爬虫不执行 JS）。
- 检查：robots 对各 AI UA 的规则、llms.txt、sitemap、跳转链、canonical、无 JS 正文量、H1/H2、标题年份与长度、description、FAQ、表格/编号列表、更新日期、作者、JSON-LD 类型与解析错误、**JSON-LD 价格 vs 正文价格**、Free 措辞、能力边界说明、图片 alt、hreflang。
- 页面要覆盖：首页、定价页、每个核心功能/工具页、对比/替代页、1–2 篇流量最高的指南。用户给了重点页就以用户为准。
- 有本地开发服务器且用户要求查未上线改动时，对 `http://localhost:<port>` 跑，但爬虫矩阵结论只对线上有意义。

**判读规则（务必遵守）**
- 伪造 UA 的 403/挑战页只是「疑似」：Cloudflare 等会区别对待伪造的认证爬虫。结论写「疑似被拦，需在 <平台> 安全日志核实」，并给出核实路径；如有 Cloudflare/Vercel MCP 或日志权限，可直接查 Security Events / 日志里真实 UA + 已验证 bot 的状态码。
- 区分用途：**搜索索引类**（OAI-SearchBot、PerplexityBot、Claude-SearchBot、Bingbot、Googlebot）和**用户触发类**（ChatGPT-User、Perplexity-User、Claude-User）被拦 = P0；**训练类**（GPTBot、ClaudeBot、Google-Extended、CCBot）被拦可能是有意为之的商业决定 → 只提示，问用户是否有意。
- robots.txt 允许 ≠ 实际放行（WAF/防爬/限流会拦）；抓取增加 ≠ 被引用增加。
- 字数、年份、表格等是「被引页面的常见特征」（相关性，不是因果），工具页、定价页可放宽字数要求。

## 第 2 步：代码侧检查（按画像自适应）

逐项查，给出文件路径和行号作证据：

1. **robots/sitemap/llms 源码 vs 线上**：源码里的规则和线上响应是否一致；多份源码是否一致；sitemap 是否含跳转 URL、noindex 页。
2. **事实一致性**（最常见的高危问题）：从画像的「价格事实出现位置」出发，把价格、套餐名、计费周期、免费额度、能力边界、品牌名写法在以下位置逐一对照——页面文案（各语言）、JSON-LD Offer、llms.txt、扩展/App 文案、FAQ。线上体检的 `price-consistency` FAIL 必须追到源头文件。
3. **渲染方式**：关键事实（价格、功能、限制、FAQ）是否 SSR/SSG 直出；是否只在客户端组件、图片、弹窗、tab 隐藏内容里。
4. **AI 来源归因**：
   - 客户端是否识别 AI referrer（chatgpt.com、perplexity.ai、gemini.google.com、claude.ai、copilot.microsoft.com 等，清单见 `references/ai-sources.md`）和 `utm_source=chatgpt.com`；
   - 首次来源（first-touch）是否随注册/付费落库并进分析工具的购买事件；
   - 分析工具里有无「AI Assistants」渠道分组；
   - 是否有「How did you hear about us」自报字段；
   - 服务端/边缘日志能否按 UA 区分 AI 爬虫（训练 / 索引 / 用户触发）。
5. **多语言**：各语言页面是否都有 hreflang、各语言事实是否同步（价格/限制常在某几种语言里过期）。
6. **对比/替代页**：是否只写可核验事实、有公开评价标准、无拉踩和无出处的数字。

## 第 3 步（可选）：AI 可见度抽测

用户要「看 AI 现在怎么说我们」时做。完整协议、样本量和记录模板见 `references/visibility-sampling.md`。要点：

- 问题集用**不带品牌名**的问题为主（带品牌名时提及率虚高约 15 倍），按决策阶段（认知/考虑/决策/品牌核验）和问法（推荐类 vs 怎么做类）分组，先 40–100 个。
- 每题在每个引擎重复采样；摸底 ≥3 次，要下结论按目标误差算（±15pp 约 43 次）。只报**出现率**，不承诺排名，分引擎、分语言/国家看。
- 你不能替用户登录各 AI 产品采样：生成问题集与记录表，让用户（或其工具）采样后把结果贴回，你来分析「被排除的原因」：被换成竞品 / 说法矛盾 / 读不到 / 被归错品类 / 合理排除。
- 测推荐必须用无痕/无记忆会话。

## 输出格式

```markdown
# GEO 体检：<项目> · <日期>
## 项目画像（5–8 行）
## 结论（3 句话：最大风险、最快收益、建议先做什么）
## 问题清单
| 级别 | 问题 | 证据（URL/文件:行/命令输出） | 影响 | 修复方向（→ geo-guide 章节） |
P0 = AI 进不来或说错事实（索引/用户触发爬虫被拦、价格/能力事实不一致、关键页无 JS 无正文）
P1 = 读不懂或算不清（无归因、无边界说明、结构弱、跳转链、多语言事实过期）
P2 = 加分项（年份标题、表格、作者、更新日期、视频/第三方）
## 已确认没问题的项（简短）
## 需要人工核实的项（例如 Cloudflare 安全日志、训练爬虫是否有意屏蔽）
```

- 每条结论都要有证据；推断要标「推断」。
- 报告默认只在对话里给；用户要求留档时写到项目的 `docs/geo/audit-<YYYY-MM-DD>.md`（目录不存在先问）。
- 不要顺手改代码；列完清单后问用户先修哪几条，再结合 `geo-guide` 动手。

## 参考

- `references/ai-sources.md`：AI 爬虫 UA 与用途、AI referrer 域名、各平台核实方式。
- `references/visibility-sampling.md`：抽测协议、样本量表、问题集模板、记录表。
- 数据与出处：`~/.claude/skills/geo-guide/references/evidence.md`。
