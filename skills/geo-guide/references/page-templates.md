# 页型骨架与写法示例

所有骨架都是起点；按项目已有组件和设计系统实现，不要为套模板破坏现有结构。示例用通用 SaaS 场景，套用时换成项目真实事实。

## 标题公式
- 怎么做类：`How to <完成任务> (<年份>)` / `How to <任务> without <约束>`
- 推荐/榜单类：`Best <品类> for <人群/场景> in <年份>` / `<N> <品类> Compared (<年份>)`
- 对比类：`<A> vs <B>: <区别维度> (<年份>)` / `<A> Alternatives: <N> Options Compared`
- 品牌核验类：`Is <品牌> Safe? How It Works, Limits and Pricing`
- 工具页：`<品类关键词> – <核心差异/约束> | <品牌>`（标题里的 "Free" 必须与真实规则一致）
- 指南 title 30–65 字符，description 70–160 字符，写清对象 + 结果 + 条件。

## 答案块（80–150 词，自包含）
```
<一句话直接回答问题>。<产品/方法>在<条件>下可以<做到什么>，<不能做到什么>。
<1–2 个可核验的数字或事实，附来源或"截至 <日期>">。
<适合谁 / 不适合谁>。<价格或成本：套餐名、币种、周期>。
Last updated: <YYYY-MM-DD>.
```
示例（英文页）：
> You can compress most PDFs to under 1 MB in the browser by lowering image resolution, but scanned pages and heavy embedded fonts may not shrink that far. <Brand> lets you set a target size and shows the result before download; if the target can't be reached, it tells you the smallest size it achieved instead of failing silently. It does not repair damaged files or remove passwords. The free plan handles one file up to 50 MB; batch compression is on paid plans from $X/month. Last updated: 2026-11-26.

## 工具/功能页
1. H1（任务式）+ 一句副标题
2. 工具首屏（输入框/按钮，能直接用）
3. 答案块：做什么 / 不做什么 / 价格
4. `How it works`：`<ol>` 3–5 步
5. `What you can and can't see`：边界清单（前提、数据来源、延迟、不支持的情况）
6. 对比表（可选）：本工具 vs 手动方法 / 原生 App（不点名拉踩竞品）
7. 定价摘要（与定价页一致）+ 链接
8. FAQ 5–8 条（每条答案 40–80 词，首句直接回答）
9. 相关指南内链
JSON-LD：WebApplication + Offer（与正文价格一致）+ FAQPage + BreadcrumbList。

## 指南/教程页（负责被引用）
1. H1 = 用户问题 + 年份
2. 答案块（TL;DR / Key takeaways，3–5 条要点）
3. 定义/背景（为什么会有这个问题，平台规则是什么）
4. 方法对比表：方法 | 需要什么 | 能看到什么 | 限制 | 成本
5. 分方法详细步骤（`<ol>`，每步一句结论 + 细节）
6. 常见坑与安全/隐私提醒
7. 数据或实测（标注日期、样本、方法；无实测写 `[待补]`，不要编）
8. FAQ
9. 作者 + 审核 + Last updated；文末一个工具入口（不要满屏 CTA）
覆盖查询扇出：把同一任务的子问题（能不能、怎么做、要多少钱、安全吗、替代方案）放进同一页的不同 H2。

## 定价页
- `<table>`：套餐 | 适合谁 | 包含额度/功能 | 首期价 | 续费价 | 计费周期 | 币种 | 可否退款
- 文字说明免费额度/试用规则、自动续费与取消方式、退款政策链接
- JSON-LD Offer/OfferCatalog：price、priceCurrency、名称与表格完全一致；有首期优惠时说明续费价
- Last updated

## 边界 / 安全 / 可信页（"Is X legit/safe"）
- 公司与联系方式、成立时间、支付方式
- 数据来源与工作原理（不夸大）
- 明确不能做的事 + 原因
- 隐私：是否需要登录第三方账号、是否通知对方、数据保存多久
- 退款与取消、用户支持 SLA
- 外部评价链接（真实存在的第三方页面）

## 对比 / 替代页
- 开头写评价标准（价格、功能覆盖、是否需登录、数据新鲜度、支持语言、退款）及核验日期
- 对比表只放可核验事实；不确定写 "Not stated publicly (checked <date>)"
- 写清各自适合谁，包括对方更合适的场景
- 不贬损、不引用无出处数字；考虑同时争取第三方评测站做同类对比（第三方比官网更被采信）

## FAQ 写法
- 问题用用户原话（来自问题集、搜索词、客服记录）
- 首句直接回答（Yes/No/数字），再补条件
- 覆盖：能不能、怎么做、多少钱、安全吗、对方会知道吗、不支持的情况、退款
- 与 FAQPage JSON-LD 一字不差

## 新词专页
- 触发：平台新功能/改版、新说法在 Google Trends 冒头、社区出现新问题
- 先判断是否值得单独建页（`tool-site-seo-clusters` 拆页三问）；只是现有任务的新叫法时，优先在现有页面加章节和 FAQ
- 决定建页后尽快上线：H1 用新词原话，首屏即工具或直接答案，答案块解释新变化 + 我们能/不能做什么
- 提交 GSC + Bing/IndexNow + 无痕问 ChatGPT；1–2 周复测；跑通再扩成指南或独立专题
