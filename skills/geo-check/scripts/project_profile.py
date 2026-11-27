#!/usr/bin/env python3
"""Detect a web project's GEO-relevant shape so the GEO skills can adapt.

Usage: python3 project_profile.py [REPO_ROOT]   (default: cwd)
Prints a Markdown profile: framework, deploy target, production origin guesses,
robots/sitemap/llms sources, i18n, structured data, analytics/attribution,
AI-referrer & crawler handling, and where price facts live.
Read-only. Stdlib only.
"""
import json, os, re, subprocess, sys
from collections import Counter

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
SKIP = {"node_modules", ".git", ".next", "dist", "build", ".output", ".vercel", ".wrangler",
        "coverage", ".turbo", "out", "vendor", ".venv", "__pycache__", "public/_next"}
TEXT_EXT = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".vue", ".svelte", ".astro", ".json",
            ".jsonc", ".toml", ".yaml", ".yml", ".md", ".mdx", ".txt", ".html", ".py", ".php", ".go", ".rb"}
AI_REF = r"chatgpt\.com|chat\.openai\.com|perplexity\.ai|gemini\.google\.com|claude\.ai|copilot\.microsoft\.com|meta\.ai|poe\.com"
AI_UA = r"GPTBot|OAI-SearchBot|ChatGPT-User|PerplexityBot|Perplexity-User|ClaudeBot|Claude-User|Claude-SearchBot|Google-Extended|Bytespider|CCBot"


def files():
    for dp, dns, fns in os.walk(ROOT):
        rel = os.path.relpath(dp, ROOT)
        dns[:] = [d for d in dns if d not in SKIP and not d.startswith(".") or d in (".github",)]
        for f in fns:
            p = os.path.join(dp, f)
            if os.path.splitext(f)[1] in TEXT_EXT and os.path.getsize(p) < 1_500_000:
                yield os.path.relpath(p, ROOT)


ALL = list(files())


def read(rel):
    try:
        return open(os.path.join(ROOT, rel), encoding="utf-8", errors="ignore").read()
    except Exception:
        return ""


def grep(pattern, limit=12, exclude_tests=True, code_only=True):
    rx = re.compile(pattern, re.I)
    hits = []
    for rel in ALL:
        if exclude_tests and re.search(r"(\.test\.|\.spec\.|__tests__|/tests?/)", rel):
            continue
        if code_only and (re.search(r"(^|/)(docs?|reports?|daily-reports|examples?)/", rel)
                          or re.search(r"\.(md|txt)$", rel) and not rel.endswith("llms.txt")
                          or os.path.basename(rel) in ("CLAUDE.md", "AGENTS.md", "README.md")):
            continue
        if rx.search(read(rel)):
            hits.append(rel)
            if len(hits) >= limit:
                break
    return hits


def find(name_rx, limit=15):
    rx = re.compile(name_rx, re.I)
    return [f for f in ALL if rx.search(f)][:limit]


out = [f"# GEO 项目画像：{os.path.basename(ROOT)}", f"- 路径：{ROOT}"]

# framework
deps = Counter()
for pj in find(r"(^|/)package\.json$", 40):
    try:
        d = json.loads(read(pj))
        for k in ("dependencies", "devDependencies"):
            deps.update((d.get(k) or {}).keys())
    except Exception:
        pass
fw_map = [("next", "Next.js"), ("@tanstack/react-start", "TanStack Start"), ("astro", "Astro"),
          ("nuxt", "Nuxt"), ("@sveltejs/kit", "SvelteKit"), ("@remix-run/react", "Remix"),
          ("gatsby", "Gatsby"), ("vite", "Vite SPA?"), ("react-router", "React Router")]
fws = [label for key, label in fw_map if key in deps]
other = [n for n, pat in [("WordPress/PHP", r"wp-config\.php|composer\.json"), ("Hugo", r"hugo\.(toml|yaml)"),
                          ("Django", r"manage\.py"), ("Rails", r"Gemfile")] if find(pat, 1)]
out.append(f"- 框架：{', '.join(fws + other) or '未识别'}")

# deploy
deploy = []
for pat, label in [(r"vercel\.json$", "Vercel"), (r"wrangler\.(toml|jsonc?)$", "Cloudflare Workers/Pages"),
                   (r"netlify\.toml$", "Netlify"), (r"(^|/)Dockerfile$", "Docker"), (r"fly\.toml$", "Fly.io"),
                   (r"firebase\.json$", "Firebase Hosting")]:
    hits = find(pat, 3)
    if hits:
        deploy.append(f"{label}（{', '.join(hits)}）")
out.append(f"- 部署：{'; '.join(deploy) or '未识别'}")

# origin guesses
origins = Counter()
for rel in grep(r"https://[a-z0-9.-]+\.[a-z]{2,}", 300):
    if re.search(r"(robots|sitemap|config|wrangler|vercel|env|site|seo|layout|llms)", rel, re.I):
        for host in re.findall(r"https://((?:www\.)?[a-z0-9-]+\.[a-z.]{2,})", read(rel)):
            if not re.search(r"(google|github|schema\.org|w3\.org|openai|vercel|cloudflare|npmjs|mozilla|mdn|facebook|instagram|twitter|x\.com|apple|microsoft|firebase|stripe|example)", host):
                origins[host] += 1
for rel in find(r"wrangler\.(toml|jsonc?)$", 3):
    for host in re.findall(r'"pattern"\s*:\s*"([^"/*]+)', read(rel)):
        origins[host] += 20
out.append("- 线上域名候选：" + (", ".join(f"{h}({c})" for h, c in origins.most_common(4)) or "未识别，询问用户"))

# GEO surface files
def sect(title, items):
    out.append(f"- {title}：" + (", ".join(items) if items else "无"))

sect("robots 来源", find(r"(^|/)robots\.(txt|ts|js|tsx)$|robots.*\.(ts|js)$", 8))
sect("sitemap 来源", find(r"sitemap[^/]*\.(xml|ts|js|tsx)$", 8))
sect("llms.txt", find(r"llms(-full)?\.txt$|llms.*\.(ts|js)$", 6))
sect("JSON-LD 位置", grep(r"application/ld\+json", 10))
types = Counter()
for rel in grep(r"\"@type\"|'@type'|@type:", 200):
    types.update(re.findall(r"[\"']?@type[\"']?\s*:\s*[\"']([A-Za-z]+)", read(rel)))
out.append("- JSON-LD 类型：" + (", ".join(f"{t}×{n}" for t, n in types.most_common(15)) or "无"))

# i18n
locale_dirs = sorted({m.group(1) for f in ALL for m in [re.search(r"(?:messages|locales|i18n|lang)/([a-z]{2}(?:-[A-Z]{2})?)\.(json|ts|ya?ml)$", f)] if m})
sect("多语言", locale_dirs)
sect("hreflang 相关", grep(r"hreflang|alternates\s*:\s*\{?\s*languages", 6))

# analytics / attribution
an = []
for pat, label in [(r"gtag\(|googletagmanager|G-[A-Z0-9]{6,}", "GA4/GTM"), (r"posthog", "PostHog"),
                   (r"plausible", "Plausible"), (r"clarity\.ms|microsoft clarity", "Clarity"),
                   (r"umami", "Umami"), (r"mixpanel", "Mixpanel"), (r"segment\.(com|io)|analytics\.js", "Segment")]:
    if grep(pat, 1):
        an.append(label)
sect("分析工具", an)
sect("UTM/来源归因代码", grep(r"utm_source|first[_-]?touch|trafficSource|referrer", 8))
sect("AI referrer 识别", grep(AI_REF, 6))
sect("AI 爬虫 UA 处理", grep(AI_UA, 8))
sect("middleware/proxy/边缘规则", find(r"(^|/)(middleware|proxy)\.(ts|js)$|_middleware|_headers$|_redirects$", 6))

# facts
price_files = grep(r"[$€£]\s?\d{1,3}\.\d{2}|\"price\"\s*:\s*\"?\d", 20)
sect("价格事实出现位置（需口径一致）", price_files)
sect("对比/替代页", find(r"(vs|versus|alternative|compare)[^/]*(/page)?\.(tsx?|jsx?|mdx?|astro|vue)$|/(\w+-)?(vs|alternative)[-\w]*/", 10))
sect("博客/指南内容源", find(r"(blog|posts|articles|guides|docs/content)[^/]*/", 1) + find(r"blog[-\w]*\.(ts|json|mdx?)$", 4))

try:
    br = subprocess.run(["git", "-C", ROOT, "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True).stdout.strip()
    out.append(f"- git 分支：{br}")
except Exception:
    pass
print("\n".join(out))
