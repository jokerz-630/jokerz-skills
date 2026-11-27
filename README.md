# jokerz-skills

jokerz 的 Claude Code skills 合集。每个 skill 是 `skills/` 下的一个独立目录（`SKILL.md` + 可选的 `scripts/`、`references/`），可单独安装。

## Skills

| Skill | 分类 | 作用 |
|---|---|---|
| [`geo-check`](skills/geo-check/SKILL.md) | GEO | 体检：AI 爬虫能否进来、页面能否被读懂/抽取、站点事实是否一致、AI 来源流量能否归因；AI 可见度抽测协议。先识别项目再自适应检查项 |
| [`geo-guide`](skills/geo-guide/SKILL.md) | GEO | 写法与改造指导：答案块、页型骨架、结构化数据、上线清单、第三方信源、红线、效果衡量 |
| [`tool-site-seo-clusters`](skills/tool-site-seo-clusters/SKILL.md) | SEO | 规划工具站核心功能页与长尾支撑页，按搜索意图分配关键词和 URL，设计内链并验证效果 |
| [`directory-site-seo`](skills/directory-site-seo/SKILL.md) | SEO | 规划导航站和工具目录的分类、详情、对比与替代页，判断哪些筛选结果值得索引 |

## 安装

```bash
git clone https://github.com/jokerz-630/jokerz-skills.git
mkdir -p ~/.claude/skills

# 安装全部
cp -R jokerz-skills/skills/* ~/.claude/skills/

# 或只装某几个
cp -R jokerz-skills/skills/geo-check jokerz-skills/skills/geo-guide ~/.claude/skills/
```

项目级使用则复制到 `<repo>/.claude/skills/`。更新：`git pull` 后重新复制。

## 新增 skill 约定

- 目录名 = `SKILL.md` frontmatter 里的 `name`，小写短横线。
- `description` 写清「做什么 + 什么时候用（触发说法）」，与已有 skill 的边界要分清。
- 可选附带 `agents/openai.yaml`（Codex 的显示名与默认提示，Claude Code 会忽略），用于兼容 Codex。
- 相关 skill 之间写清分工并互相引用（如 GEO 写法 vs 页面结构规划），避免规则互相矛盾。
- 脚本优先用无第三方依赖的实现（Python 3 标准库 / Node 内置模块），放 `scripts/`；长参考资料放 `references/`，在 SKILL.md 里按需引用。
- 不写入任何具体公司/项目的私有信息；需要项目信息时在运行时识别。
- 在上面的 Skills 表格里登记一行。

---

## GEO skills 补充说明

在 Claude Code 中直接说「做一次 GEO 体检」「按 GEO 改写定价页」，或输入 `/geo-check`、`/geo-guide`。

脚本可单独运行（Python 3 标准库）：

```bash
python3 skills/geo-check/scripts/project_profile.py <repo-root>                      # 项目画像
python3 skills/geo-check/scripts/page_audit.py --site https://example.com --limit 8   # 线上体检
python3 skills/geo-check/scripts/page_audit.py https://example.com/pricing --no-ua-matrix
```

- 伪造爬虫 UA 的 403 只是「疑似被拦」，需在 Cloudflare / Vercel 等平台的安全日志核实。
- `skills/geo-guide/references/evidence.md` 汇总了 GEO汇 2026 大会讲者资料、GEO 公开课、GEOLab 等公开资料中的数据，均为观察性统计（相关性，非因果），引用时注明时间与出处。
