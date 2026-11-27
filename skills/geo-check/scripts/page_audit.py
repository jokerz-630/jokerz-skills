#!/usr/bin/env python3
"""GEO page audit (project-agnostic).

Fetches each URL as a browser and as the main AI / search crawlers, then
inspects the raw (no-JS) HTML the way most AI crawlers see it.

Usage:
  python3 page_audit.py URL [URL ...] [--no-ua-matrix] [--json]
  python3 page_audit.py --site https://example.com [--limit 8]   # robots.txt + llms.txt + pages picked from sitemap

Stdlib only. Spoofed crawler UAs are an approximation: Cloudflare can treat a
spoofed verified-bot UA differently from the real bot, so confirm any block in
Cloudflare Security Events / server logs before acting on it.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

# name -> (purpose, UA string)
CRAWLERS = {
    "GPTBot": ("training", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; GPTBot/1.2; +https://openai.com/gptbot)"),
    "OAI-SearchBot": ("search-index", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; OAI-SearchBot/1.0; +https://openai.com/searchbot)"),
    "ChatGPT-User": ("user-fetch", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; ChatGPT-User/1.0; +https://openai.com/bot)"),
    "PerplexityBot": ("search-index", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; PerplexityBot/1.0; +https://perplexity.ai/perplexitybot)"),
    "Perplexity-User": ("user-fetch", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; Perplexity-User/1.0; +https://perplexity.ai/perplexity-user)"),
    "ClaudeBot": ("training", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; ClaudeBot/1.0; +claudebot@anthropic.com)"),
    "Claude-User": ("user-fetch", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; Claude-User/1.0; +Claude-User@anthropic.com)"),
    "Bingbot": ("search-index", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm) Chrome/131.0.0.0 Safari/537.36"),
    "Googlebot": ("search-index", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; Googlebot/2.1; +http://www.google.com/bot.html) Chrome/131.0.0.0 Safari/537.36"),
}

ROBOTS_TOKENS = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "PerplexityBot", "ClaudeBot",
                 "Claude-User", "Claude-SearchBot", "Google-Extended", "Bingbot", "Googlebot"]

# Paths that commonly hold "fact" pages; used to prioritise sitemap URLs.
PRIORITY_HINTS = ("pricing", "plans", "about", "faq", "vs", "alternative", "how-", "guide", "review")

CHALLENGE_MARKERS = ["just a moment", "cf-chl", "challenge-platform", "attention required",
                     "enable javascript and cookies", "cf-turnstile", "access denied"]

YEAR_RE = re.compile(r"\b20(2[4-9]|3\d)\b")
PRICE_RE = re.compile(r"(?:US)?\$\s?(\d{1,3}(?:\.\d{2})?)")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def _fetch_once(url: str, ua: str, timeout: int) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "text/html,*/*;q=0.8",
                                               "Accept-Language": "en-US,en;q=0.9"})
    try:
        with _OPENER.open(req, timeout=timeout) as resp:
            body = resp.read(3_000_000).decode(resp.headers.get_content_charset() or "utf-8", "replace")
            return {"status": resp.status, "body": body, "location": None, "error": None}
    except urllib.error.HTTPError as e:
        body = ""
        try:
            body = e.read(200_000).decode("utf-8", "replace")
        except Exception:
            pass
        return {"status": e.code, "body": body, "location": e.headers.get("Location"), "error": None}
    except Exception as e:  # network error
        return {"status": None, "body": "", "location": None, "error": str(e)}


def fetch(url: str, ua: str, timeout: int = 20, max_hops: int = 5) -> dict:
    """Fetch following up to max_hops redirects (incl. 308); records the chain."""
    chain = []
    for _ in range(max_hops + 1):
        r = _fetch_once(url, ua, timeout)
        if r["status"] in (301, 302, 303, 307, 308) and r["location"]:
            chain.append(f"{r['status']}→{r['location']}")
            url = urljoin(url, r["location"])
            continue
        r["final_url"] = url
        r["redirects"] = chain
        return r
    return {"status": None, "body": "", "final_url": url, "redirects": chain, "error": "too many redirects"}


class PageParser(HTMLParser):
    SKIP = {"script", "style", "noscript", "template", "svg"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.meta = {}
        self.links = []
        self.headings = []  # (tag, text)
        self.jsonld_raw = []
        self.counts = {"table": 0, "ol": 0, "ul": 0, "time": 0, "img": 0, "img_no_alt": 0}
        self.text_parts = []
        self._stack = []
        self._skip_depth = 0
        self._in_title = False
        self._heading = None
        self._jsonld = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script" and (a.get("type") or "").lower() == "application/ld+json":
            self._jsonld = []
        if tag in self.SKIP:
            self._skip_depth += 1
        if tag == "title":
            self._in_title = True
        elif tag == "meta":
            key = (a.get("name") or a.get("property") or "").lower()
            if key:
                self.meta[key] = a.get("content") or ""
        elif tag == "link":
            self.links.append(a)
        elif tag in ("h1", "h2", "h3"):
            self._heading = [tag, ""]
        elif tag in self.counts:
            self.counts[tag] += 1
            if tag == "img" and not (a.get("alt") or "").strip():
                self.counts["img_no_alt"] += 1
        if tag in ("p", "li", "div", "br", "tr", "section", "h1", "h2", "h3", "h4"):
            self.text_parts.append("\n")

    def handle_endtag(self, tag):
        if tag == "script" and self._jsonld is not None:
            self.jsonld_raw.append("".join(self._jsonld))
            self._jsonld = None
        if tag in self.SKIP and self._skip_depth:
            self._skip_depth -= 1
        if tag == "title":
            self._in_title = False
        if self._heading and tag == self._heading[0]:
            self.headings.append((self._heading[0], " ".join(self._heading[1].split())))
            self._heading = None

    def handle_data(self, data):
        if self._jsonld is not None:
            self._jsonld.append(data)
            return
        if self._in_title:
            self.title += data
            return
        if self._skip_depth:
            return
        if self._heading:
            self._heading[1] += data
        self.text_parts.append(data)

    @property
    def text(self) -> str:
        return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", "".join(self.text_parts))).strip()


def jsonld_types(raw_blocks):
    types, offers_prices, dates = [], [], []

    def walk(node):
        if isinstance(node, dict):
            t = node.get("@type")
            if isinstance(t, list):
                types.extend(map(str, t))
            elif t:
                types.append(str(t))
            if "price" in node:
                offers_prices.append(str(node["price"]))
            for k in ("dateModified", "datePublished"):
                if node.get(k):
                    dates.append(f"{k}={node[k]}")
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    errors = 0
    for raw in raw_blocks:
        try:
            walk(json.loads(raw))
        except Exception:
            errors += 1
    return types, offers_prices, dates, errors


def word_count(text: str) -> int:
    latin = len(re.findall(r"[A-Za-zÀ-ÿ0-9']+", text))
    cjk = len(re.findall(r"[぀-ヿ一-鿿가-힯฀-๿]", text))
    return latin + cjk // 2


def looks_like_challenge(res) -> bool:
    body = res["body"][:20000].lower()
    return res["status"] in (403, 429, 503) or any(m in body for m in CHALLENGE_MARKERS)


def audit_page(url: str, ua_matrix: bool) -> dict:
    out = {"url": url, "checks": [], "crawlers": {}}
    base = fetch(url, BROWSER_UA)
    out["status"] = base["status"]
    out["redirects"] = base.get("redirects", [])
    if base.get("redirects"):
        out["checks"].append(("WARN", "redirect", "URL 有跳转：" + " ; ".join(base["redirects"])
                              + "（sitemap、内链、llms.txt 应直接用最终 URL）"))
    if base["error"] or not base["body"]:
        out["checks"].append(("FAIL", "fetch", f"浏览器 UA 抓取失败: {base['error'] or base['status']}"))
        return out

    p = PageParser()
    p.feed(base["body"])
    text = p.text
    wc = word_count(text)
    types, offer_prices, dates, ld_err = jsonld_types(p.jsonld_raw)
    h1 = [h for t, h in p.headings if t == "h1"]
    h2 = [h for t, h in p.headings if t == "h2"]
    title = " ".join(p.title.split())
    desc = p.meta.get("description", "")
    canonical = next((l.get("href") for l in p.links if (l.get("rel") or "").lower() == "canonical"), None)
    hreflang = [l for l in p.links if l.get("hreflang")]
    robots_meta = p.meta.get("robots", "")
    text_prices = sorted(set(PRICE_RE.findall(text)))
    lowered = text.lower()

    out["facts"] = {
        "title": title, "description": desc, "canonical": canonical, "h1": h1,
        "h2_count": len(h2), "word_count_no_js": wc, "jsonld_types": sorted(set(types)),
        "jsonld_offer_prices": sorted(set(offer_prices)), "text_prices": text_prices,
        "jsonld_dates": dates[:4], "hreflang_count": len(hreflang), "counts": p.counts,
        "first_300_chars": text[:300],
    }
    c = out["checks"]
    add = lambda lvl, key, msg: c.append((lvl, key, msg))

    # crawlability
    if "noindex" in robots_meta.lower():
        add("FAIL", "robots-meta", f"meta robots = {robots_meta}")
    add("PASS" if canonical else "WARN", "canonical", canonical or "缺少 canonical")
    # no-JS readability
    if wc < 150:
        add("FAIL", "no-js-text", f"无 JS 正文仅 {wc} 词：多数 AI 爬虫不执行 JS，关键事实可能读不到")
    elif wc < 600:
        add("WARN", "no-js-text", f"无 JS 正文 {wc} 词；被高频引用页面中位约 1500–2200 词（工具页可放宽）")
    else:
        add("PASS", "no-js-text", f"无 JS 正文 {wc} 词")
    # structure
    add("PASS" if len(h1) == 1 else "WARN", "h1", f"H1 数量 {len(h1)}: {h1[:2]}")
    add("PASS" if len(h2) >= 5 else "WARN", "h2", f"H2 数量 {len(h2)}（被引页面多数 ≥5 个小标题）")
    add("PASS" if YEAR_RE.search(title) else "INFO", "title-year", f"标题{'含' if YEAR_RE.search(title) else '不含'}年份：{title}")
    add("PASS" if 30 <= len(title) <= 65 else "WARN", "title-length", f"标题长度 {len(title)}")
    add("PASS" if 70 <= len(desc) <= 170 else "WARN", "description", f"description 长度 {len(desc)}")
    has_faq = "FAQPage" in types or any(re.search(r"\bFAQ|frequently asked|questions\b", h, re.I) for _, h in p.headings)
    add("PASS" if has_faq else "WARN", "faq", "有 FAQ" if has_faq else "未发现 FAQ（被引页面 58% 有 FAQ）")
    add("PASS" if p.counts["table"] else "INFO", "table", f"<table> 数量 {p.counts['table']}（对比/价格表利于抽取）")
    add("PASS" if p.counts["ol"] else "INFO", "ordered-list", f"<ol> 数量 {p.counts['ol']}（步骤/编号榜单）")
    has_date = bool(dates) or p.counts["time"] or re.search(r"(updated|last updated|更新)", lowered)
    add("PASS" if has_date else "WARN", "freshness", f"更新日期信号: {dates[:2] or ('<time>' if p.counts['time'] else '文本') if has_date else '无'}")
    has_author = "Person" in types or re.search(r"\b(written|reviewed) by\b|\bauthor\b", lowered)
    add("PASS" if has_author else "INFO", "author", "有作者/审核署名" if has_author else "未发现作者署名（指南/对比页建议加）")
    # structured data
    if ld_err:
        add("FAIL", "jsonld", f"{ld_err} 个 JSON-LD 块解析失败")
    add("PASS" if types else "WARN", "jsonld-types", ", ".join(sorted(set(types))) or "无 JSON-LD")
    # fact consistency
    if offer_prices and text_prices:
        def norm(v):
            try:
                return f"{float(v):.2f}"
            except ValueError:
                return v
        missing = sorted(set(map(norm, offer_prices)) - set(map(norm, text_prices)))
        add("FAIL" if missing else "PASS", "price-consistency",
            f"JSON-LD 价格 {sorted(set(offer_prices))} vs 正文价格 {text_prices}" + (f"；正文缺少 {missing}" if missing else ""))
    if re.search(r"\bfree\b", title + " " + desc, re.I):
        qualified = re.search(r"preview|check .* for free|free (preview|check)|for free", desc, re.I)
        add("PASS" if qualified else "WARN", "free-claim",
            "title/description 含 Free：确认与积分/会员规则一致（矛盾会被 AI 判为可疑）")
    # boundaries
    if not re.search(r"\b(cannot|can't|can not|doesn't|does not|won't|not supported|not available|"
                     r"limitations?|limits|requirements?|not (a good fit|for you)|who (it|this) is(n't| not) for)\b", lowered):
        add("WARN", "boundaries", "正文未发现能力边界说明（限制 / 不支持什么 / 不适合谁）")
    if p.counts["img"] and p.counts["img_no_alt"]:
        add("WARN", "img-alt", f"{p.counts['img_no_alt']}/{p.counts['img']} 张图片缺 alt")
    add("INFO", "hreflang", f"hreflang 链接 {len(hreflang)} 个")

    if ua_matrix:
        for name, (purpose, ua) in CRAWLERS.items():
            r = fetch(url, ua)
            blocked = r["error"] is not None or looks_like_challenge(r)
            out["crawlers"][name] = {"purpose": purpose, "status": r["status"], "bytes": len(r["body"]),
                                     "blocked_or_challenged": blocked, "error": r["error"]}
            if blocked:
                lvl = "WARN" if purpose == "training" else "FAIL"
                add(lvl, f"crawler:{name}", f"{name}({purpose}) 返回 {r['status'] or r['error']}，疑似被拦/挑战页"
                    "（伪造 UA 结果仅供参考，需在 Cloudflare Security Events 核实）")
    return out


def parse_robots(body: str) -> dict:
    groups, current, result = [], None, {}
    for line in body.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        k, v = [x.strip() for x in line.split(":", 1)]
        k = k.lower()
        if k == "user-agent":
            if current is None or current["rules"]:
                current = {"agents": [], "rules": []}
                groups.append(current)
            current["agents"].append(v.lower())
        elif k in ("allow", "disallow") and current is not None:
            current["rules"].append((k, v))
    for token in ROBOTS_TOKENS:
        g = next((g for g in groups if token.lower() in g["agents"]), None) or \
            next((g for g in groups if "*" in g["agents"]), None)
        root_blocked = bool(g) and any(k == "disallow" and v == "/" for k, v in g["rules"])
        result[token] = "BLOCKED /" if root_blocked else "allowed"
    return result


def audit_site(origin: str) -> dict:
    origin = origin.rstrip("/")
    site = {"origin": origin}
    robots = fetch(origin + "/robots.txt", BROWSER_UA)
    site["robots_status"] = robots["status"]
    site["robots"] = parse_robots(robots["body"]) if robots["status"] == 200 else {}
    site["sitemap_declared"] = "sitemap:" in robots["body"].lower()
    llms = fetch(origin + "/llms.txt", BROWSER_UA)
    site["llms_status"] = llms["status"]
    site["llms_prices"] = sorted(set(PRICE_RE.findall(llms["body"]))) if llms["status"] == 200 else []
    m = re.search(r"Last updated:\s*([0-9-]+)", llms["body"])
    site["llms_last_updated"] = m.group(1) if m else None
    sm_urls = re.findall(r"(?im)^sitemap:\s*(\S+)", robots["body"]) or [origin + "/sitemap.xml"]
    locs = []
    for sm in sm_urls[:3]:
        r = fetch(sm, BROWSER_UA)
        found = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", r["body"])
        if "<sitemapindex" in r["body"]:  # descend one level
            for child in found[:5]:
                locs += re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", fetch(child, BROWSER_UA)["body"])
        else:
            locs += found
    site["sitemap_url_count"] = len(locs)
    site["sitemap_urls"] = locs
    return site


def pick_pages(origin: str, locs: list, limit: int) -> list:
    """Home + priority fact pages + shortest remaining paths, default-locale first."""
    origin = origin.rstrip("/")
    same = [u for u in dict.fromkeys(locs) if urlparse(u).netloc == urlparse(origin).netloc]
    default = [u for u in same if not re.match(r"^/[a-z]{2}(-[a-z]{2})?(/|$)", urlparse(u).path, re.I)] or same
    picked = [origin + "/"]
    picked += [u for u in default if any(h in urlparse(u).path.lower() for h in PRIORITY_HINTS)]
    picked += sorted(default, key=lambda u: (urlparse(u).path.count("/"), len(u)))
    out, seen = [], set()
    for u in picked:
        key = u.rstrip("/")
        if key not in seen:
            seen.add(key)
            out.append(u)
        if len(out) >= limit:
            break
    return out


def render(pages, site=None) -> str:
    lines = ["# GEO 页面体检报告", ""]
    if site:
        lines += [f"## 站点：{site['origin']}",
                  f"- robots.txt: HTTP {site['robots_status']}，声明 sitemap: {site['sitemap_declared']}",
                  "- robots 规则：" + ", ".join(f"{k}={v}" for k, v in site["robots"].items()),
                  f"- llms.txt: HTTP {site['llms_status']}，价格 {site['llms_prices']}，Last updated {site['llms_last_updated']}",
                  f"- sitemap URL 数: {site.get('sitemap_url_count')}", ""]
    order = {"FAIL": 0, "WARN": 1, "INFO": 2, "PASS": 3}
    for pg in pages:
        lines.append(f"## {pg['url']}  (HTTP {pg.get('status')})")
        f = pg.get("facts")
        if f:
            lines.append(f"- title: {f['title']}")
            lines.append(f"- 无 JS 正文开头: {f['first_300_chars'][:200]!r}")
        for lvl, key, msg in sorted(pg["checks"], key=lambda x: order[x[0]]):
            lines.append(f"- **{lvl}** `{key}` {msg}")
        if pg["crawlers"]:
            row = " | ".join(f"{n}:{v['status']}{'⚠' if v['blocked_or_challenged'] else ''}" for n, v in pg["crawlers"].items())
            lines.append(f"- 爬虫矩阵: {row}")
        lines.append("")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("urls", nargs="*")
    ap.add_argument("--site", help="站点 origin，额外检查 robots.txt / llms.txt，并在未给 URL 时体检关键页")
    ap.add_argument("--limit", type=int, default=8, help="--site 且未给 URL 时，从 sitemap 选取的页面数")
    ap.add_argument("--no-ua-matrix", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    urls = list(args.urls)
    site = audit_site(args.site) if args.site else None
    if args.site and not urls:
        urls = pick_pages(args.site, site.get("sitemap_urls", []), args.limit)
    if site:
        site.pop("sitemap_urls", None)
    if not urls:
        ap.error("需要至少一个 URL 或 --site")
    for u in urls:
        if urlparse(u).scheme not in ("http", "https"):
            ap.error(f"非法 URL: {u}")
    pages = [audit_page(u, not args.no_ua_matrix) for u in urls]
    if args.json:
        print(json.dumps({"site": site, "pages": pages}, ensure_ascii=False, indent=2))
    else:
        print(render(pages, site))


if __name__ == "__main__":
    sys.exit(main())
