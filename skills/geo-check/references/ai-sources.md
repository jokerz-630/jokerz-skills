# AI 爬虫与 AI 来源清单

> 清单会变。以各厂商官方文档为准；不确定时用 WebSearch 查最新 UA 和 IP 段，不要凭记忆新增。

## 爬虫（按用途分开统计、分开授权）

| 厂商 | UA token | 用途 | 拦截影响 |
|---|---|---|---|
| OpenAI | `GPTBot` | 训练 | 不影响 ChatGPT 搜索引用（商业决定） |
| OpenAI | `OAI-SearchBot` | ChatGPT 搜索索引 | **拦了基本不会出现在 ChatGPT 搜索结果** |
| OpenAI | `ChatGPT-User` | 用户提问时实时读页 | **拦了＝候选页读不到** |
| Perplexity | `PerplexityBot` | 索引 | **重要** |
| Perplexity | `Perplexity-User` | 用户触发 | **重要** |
| Anthropic | `ClaudeBot` | 训练 | 商业决定 |
| Anthropic | `Claude-SearchBot` | 搜索索引 | 重要 |
| Anthropic | `Claude-User` | 用户触发 | 重要 |
| Google | `Googlebot` | 搜索 + AI Overviews/AI Mode | **拦了 Google AI 全没了** |
| Google | `Google-Extended`（robots token，不是 UA） | Gemini 训练/grounding 授权 | 商业决定；不影响 Google 搜索 |
| Microsoft | `bingbot` | Bing 索引（Copilot；ChatGPT 搜索部分借用 Bing 索引） | **重要** |
| Common Crawl | `CCBot` | 公共语料（多家训练用） | 商业决定 |
| ByteDance | `Bytespider` | 训练 | 商业决定 |

参考数据（哥飞的站，23 天）：GPTBot 38 次、OAI-SearchBot 719 次、ChatGPT-User 2399 次、PerplexityBot 498 次、Bingbot 499 次、Googlebot 477 次。→ 用户触发类远多于训练类。

### 核实方法（伪造 UA 测试不能作结论）
- **Cloudflare**：Security → Events，按 UA / "Verified bot" 过滤，看 action（block / managed challenge / skip）；检查 Bots → Bot Fight Mode、"Block AI bots"、AI Crawl Control 的逐爬虫设置；托管 robots.txt 是否覆盖了源站 robots。
- **Vercel**：Firewall 日志、Attack Challenge Mode、Bot Protection 规则；或 Log Drain 按 UA 统计。
- **自建**：access log 按 UA + 官方 IP 段（OpenAI/Perplexity/Anthropic 均公布 IP 段 JSON）验证。
- 只有「UA 声明 + IP 核验」都成立才算真爬虫；缺数据记为「未知」，不要当成 0（GEOInflow 的做法）。

## AI 来源 referrer（用于流量归因）

| 来源 | 匹配 |
|---|---|
| ChatGPT | `chatgpt.com`, `chat.openai.com`, `utm_source=chatgpt.com`（ChatGPT 外链常自动附带） |
| Perplexity | `perplexity.ai`, `www.perplexity.ai` |
| Gemini | `gemini.google.com`, `bard.google.com` |
| Claude | `claude.ai` |
| Copilot | `copilot.microsoft.com`, `www.bing.com/chat`（Bing 搜索本身不要算 AI） |
| Meta AI | `meta.ai` |
| 其他 | `poe.com`, `you.com`, `phind.com`, `kagi.com/assistant`, `grok.com`, `x.com/i/grok`, `chat.deepseek.com`, `kimi.moonshot.cn`, `doubao.com` |

注意：
- Google AI Overviews / AI Mode 的点击在 referrer 上就是 `google.com`，**无法与普通自然搜索区分**；只能靠 GSC 与品牌词趋势间接看。
- App 内点开、复制链接、换设备都会丢 referrer → 需要「How did you hear about us」自报来补。
- 按**首次来源**记功劳：用户常常今天从 ChatGPT 来、明天直接打开网址付款。
- 「直接访问」先扣机器人：哥飞的站 913 个 direct 中可确认真人浏览器的约 170 个。

## 归因实现模式（按项目画像选）

- **客户端**：首次落地读取 `document.referrer` + URL 参数 → 映射 `ai_source`（chatgpt/perplexity/gemini/claude/copilot/other_ai）→ 和 UTM 一起存 first-touch（cookie/localStorage，遵守 consent）→ 注册/下单时随请求带到服务端落库，并作为购买事件参数发给分析工具。
- **分析工具**：GA4 建自定义渠道组 "AI Assistants"（source 正则匹配上表）；PostHog/Plausible 等用 referrer 分组。
- **服务端/边缘**：middleware / Worker 里按 UA 打标签写日志（不要据此拦截或给爬虫不同内容——会被视为 cloaking）。
- **自报**：注册后或购买成功页加一个可跳过单选，选项含 ChatGPT / Perplexity / Google / Gemini / Claude / Reddit / YouTube / Friend / Other。
- **专属标记**（可选）：仅在 llms.txt、AI 向内容里出现的优惠码或带 `utm_source=llm` 的落地页，用于粗略直接归因。
