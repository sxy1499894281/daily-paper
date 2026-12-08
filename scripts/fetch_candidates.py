#!/usr/bin/env python3
"""Fetch fresh paper candidates from arXiv + Hugging Face Daily Papers and enrich with OpenAlex/GitHub signals.

Zero external dependencies (Python 3.9+ stdlib only).
Designed for high-recall fresh tracking driven by profile/topics.json & profile/watchlist.json.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
ARXIV_API = "https://export.arxiv.org/api/query"
HF_DAILY_API = "https://huggingface.co/api/daily_papers"
SEMANTIC_SCHOLAR_API = "https://api.semanticscholar.org/graph/v1/paper/ARXIV:{arxiv_id}?fields=title,citationCount,url,year"
OPENALEX_API = "https://api.openalex.org/works/https://doi.org/10.48550/arXiv.{arxiv_id}"
GITHUB_REPO_API = "https://api.github.com/repos/{owner}/{repo}"

USER_AGENT = "daily-paper-skill/1.1"
ARXIV_ID_RE = re.compile(r"(?:arxiv\.org/(?:abs|pdf)/)?(\d{4}\.\d{4,5})(?:v\d+)?", re.I)
GITHUB_URL_RE = re.compile(r"https?://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)")

ATOM_NS = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}


def shanghai_today() -> dt.date:
    tz = dt.timezone(dt.timedelta(hours=8))
    return dt.datetime.now(tz).date()


def normalize_title(title: str) -> str:
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", title.lower())


def normalize_arxiv_id(raw: str) -> str | None:
    m = ARXIV_ID_RE.search(raw)
    return m.group(1) if m else None


def http_get_bytes(url: str, timeout: int = 20, headers: dict[str, str] | None = None) -> bytes | None:
    req_headers = {"User-Agent": USER_AGENT}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        print(f"[warn] GET failed {url}: {exc}", file=sys.stderr)
        return None


def http_get_json(url: str, timeout: int = 20, headers: dict[str, str] | None = None) -> Any | None:
    raw = http_get_bytes(url, timeout=timeout, headers=headers)
    if raw is None:
        return None
    try:
        return json.loads(raw.decode("utf-8"))
    except Exception as exc:
        print(f"[warn] JSON parse failed {url}: {exc}", file=sys.stderr)
        return None


def extract_github_repos(text: str) -> list[str]:
    repos: list[str] = []
    seen: set[str] = set()
    for owner, repo in GITHUB_URL_RE.findall(text or ""):
        repo_clean = repo.rstrip(".,;:)]}'\"")
        if repo_clean.endswith(".git"):
            repo_clean = repo_clean[:-4]
        if owner.lower() in {"sponsors", "features", "topics", "orgs"}:
            continue
        url = f"https://github.com/{owner}/{repo_clean}"
        key = url.lower()
        if key not in seen:
            seen.add(key)
            repos.append(url)
    return repos


def load_archive_index(issues_dir: Path) -> tuple[set[str], set[str], set[str]]:
    ids: set[str] = set()
    titles: set[str] = set()
    urls: set[str] = set()
    if not issues_dir.exists():
        return ids, titles, urls
    for p in sorted(issues_dir.glob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        for sec in data.get("sections", []):
            for paper in sec.get("papers", []):
                pid = str(paper.get("id") or "").strip().lower()
                if pid:
                    ids.add(re.sub(r"v\d+$", "", pid))
                title = str(paper.get("title") or "")
                if title:
                    titles.add(normalize_title(title))
                url = str(paper.get("url") or "").strip()
                if url:
                    urls.add(url)
    return ids, titles, urls


def query_arxiv(search_query: str, max_results: int = 12) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode(
        {
            "search_query": search_query,
            "start": 0,
            "max_results": max_results,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
        }
    )
    raw = http_get_bytes(f"{ARXIV_API}?{params}", timeout=25)
    if not raw:
        return []
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        print(f"[warn] arXiv XML parse error: {exc}", file=sys.stderr)
        return []

    results: list[dict[str, Any]] = []
    for entry in root.findall("atom:entry", ATOM_NS):
        entry_id = (entry.findtext("atom:id", default="", namespaces=ATOM_NS) or "").strip()
        arxiv_id = normalize_arxiv_id(entry_id)
        if not arxiv_id:
            continue
        title = " ".join((entry.findtext("atom:title", default="", namespaces=ATOM_NS) or "").split())
        abstract = " ".join((entry.findtext("atom:summary", default="", namespaces=ATOM_NS) or "").split())
        published = (entry.findtext("atom:published", default="", namespaces=ATOM_NS) or "")[:10]
        updated = (entry.findtext("atom:updated", default="", namespaces=ATOM_NS) or "")[:10]
        authors = [
            (a.findtext("atom:name", default="", namespaces=ATOM_NS) or "").strip()
            for a in entry.findall("atom:author", ATOM_NS)
        ]
        categories = [c.attrib.get("term", "") for c in entry.findall("atom:category", ATOM_NS)]
        comment = (entry.findtext("arxiv:comment", default="", namespaces=ATOM_NS) or "").strip()
        repo_urls = extract_github_repos(f"{abstract} {comment}")
        results.append(
            {
                "id": f"arxiv:{arxiv_id}",
                "arxiv_id": arxiv_id,
                "title": title,
                "authors": authors[:8],
                "published_on": published,
                "updated_on": updated,
                "url": f"https://arxiv.org/abs/{arxiv_id}",
                "abstract": abstract,
                "categories": [c for c in categories if c],
                "comment": comment,
                "repo_urls": repo_urls,
                "sources": ["arxiv"],
            }
        )
    return results


def fetch_hf_daily_papers(target_date: dt.date, lookback_days: int = 3) -> list[dict[str, Any]]:
    seen: dict[str, dict[str, Any]] = {}
    for offset in range(max(1, lookback_days)):
        d = target_date - dt.timedelta(days=offset)
        payload = http_get_json(f"{HF_DAILY_API}?date={d.isoformat()}", timeout=20)
        if not isinstance(payload, list):
            continue
        for item in payload:
            paper = item.get("paper") or {}
            raw_id = str(paper.get("id") or "")
            arxiv_id = normalize_arxiv_id(raw_id)
            if not arxiv_id:
                continue
            key = f"arxiv:{arxiv_id}"
            title = " ".join(str(paper.get("title") or item.get("title") or "").split())
            abstract = " ".join(str(paper.get("summary") or item.get("summary") or "").split())
            pub = str(paper.get("publishedAt") or item.get("publishedAt") or d.isoformat())[:10]
            upvotes = paper.get("upvotes")
            num_comments = item.get("numComments")
            gh_repo = paper.get("githubRepo")
            repo_urls = extract_github_repos(abstract)
            if isinstance(gh_repo, str) and gh_repo.startswith("https://github.com/"):
                if gh_repo.lower() not in {r.lower() for r in repo_urls}:
                    repo_urls.insert(0, gh_repo)
            authors = [
                str(a.get("name") or "").strip()
                for a in (paper.get("authors") or [])
                if isinstance(a, dict) and a.get("name")
            ]
            seen[key] = {
                "id": key,
                "arxiv_id": arxiv_id,
                "title": title,
                "authors": authors[:8],
                "published_on": pub,
                "updated_on": pub,
                "url": f"https://arxiv.org/abs/{arxiv_id}",
                "abstract": abstract,
                "categories": [],
                "comment": "",
                "repo_urls": repo_urls,
                "hf": {
                    "url": f"https://huggingface.co/papers/{arxiv_id}",
                    "votes": upvotes if isinstance(upvotes, int) else None,
                    "comments": num_comments if isinstance(num_comments, int) else None,
                    "observed_on": target_date.isoformat(),
                },
                "sources": ["huggingface_daily_papers"],
            }
    return list(seen.values())


_S2_RATE_LIMITED = False


def titles_roughly_match(expected: str, actual: str) -> bool:
    if not expected or not actual:
        return True
    a = normalize_title(expected)
    b = normalize_title(actual)
    if not a or not b:
        return True
    if a == b or a in b or b in a:
        return True
    toks_a = set(re.findall(r"[a-z0-9]{3,}", expected.lower()))
    toks_b = set(re.findall(r"[a-z0-9]{3,}", actual.lower()))
    if not toks_a or not toks_b:
        return True
    overlap = len(toks_a & toks_b) / max(1, min(len(toks_a), len(toks_b)))
    return overlap >= 0.6


def enrich_semantic_scholar(arxiv_id: str, title: str, observed_on: str) -> dict[str, Any] | None:
    global _S2_RATE_LIMITED
    if _S2_RATE_LIMITED:
        return None
    url = SEMANTIC_SCHOLAR_API.format(arxiv_id=arxiv_id)
    headers: dict[str, str] = {"User-Agent": USER_AGENT}
    api_key = os.environ.get("S2_API_KEY") or os.environ.get("SEMANTIC_SCHOLAR_API_KEY")
    if api_key:
        headers["x-api-key"] = api_key
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            _S2_RATE_LIMITED = True
            print("[warn] Semantic Scholar HTTP 429 rate-limited; falling back to OpenAlex for remaining candidates.", file=sys.stderr)
        elif exc.code != 404:
            print(f"[warn] Semantic Scholar HTTP {exc.code} for {arxiv_id}", file=sys.stderr)
        return None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        print(f"[warn] Semantic Scholar failed for {arxiv_id}: {exc}", file=sys.stderr)
        return None

    if not isinstance(data, dict) or data.get("citationCount") is None:
        return None
    if not titles_roughly_match(title, str(data.get("title") or "")):
        return None
    paper_url = str(data.get("url") or f"https://www.semanticscholar.org/search?q={urllib.parse.quote(arxiv_id)}")
    return {
        "kind": "citations",
        "count": int(data["citationCount"]),
        "source": "Semantic Scholar",
        "url": paper_url,
        "observed_on": observed_on,
    }


def enrich_openalex(arxiv_id: str, title: str, observed_on: str) -> dict[str, Any] | None:
    email = os.environ.get("OPENALEX_EMAIL", "")
    url = OPENALEX_API.format(arxiv_id=arxiv_id)
    if email:
        url = f"{url}?mailto={urllib.parse.quote(email)}"
    data = http_get_json(url, timeout=15)
    if not isinstance(data, dict) or "cited_by_count" not in data:
        return None
    if not titles_roughly_match(title, str(data.get("title") or data.get("display_name") or "")):
        return None
    oa_id = data.get("id") or url
    return {
        "kind": "citations",
        "count": int(data["cited_by_count"]),
        "source": "OpenAlex",
        "url": str(oa_id),
        "observed_on": observed_on,
    }


def enrich_best_citation(arxiv_id: str, title: str, observed_on: str) -> dict[str, Any] | None:
    """Query Semantic Scholar and OpenAlex, returning the single best verified record (never summing)."""
    s2 = enrich_semantic_scholar(arxiv_id, title, observed_on)
    oa = enrich_openalex(arxiv_id, title, observed_on)
    if s2 and oa:
        # Prefer the better-merged higher verified count; break ties in favor of Semantic Scholar
        return s2 if s2["count"] >= oa["count"] else oa
    return s2 or oa


_GH_TOKEN_CACHE: str | None = None


def resolve_github_token() -> str | None:
    global _GH_TOKEN_CACHE
    if _GH_TOKEN_CACHE is not None:
        return _GH_TOKEN_CACHE or None
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        try:
            proc = subprocess.run(
                ["gh", "auth", "token"],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                token = proc.stdout.strip()
        except Exception:
            token = ""
    _GH_TOKEN_CACHE = token or ""
    return _GH_TOKEN_CACHE or None


def enrich_github(repo_url: str, observed_on: str) -> dict[str, Any] | None:
    m = GITHUB_URL_RE.match(repo_url)
    if not m:
        return None
    owner, repo = m.group(1), m.group(2)
    headers: dict[str, str] = {"Accept": "application/vnd.github+json"}
    token = resolve_github_token()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = http_get_json(GITHUB_REPO_API.format(owner=owner, repo=repo), timeout=15, headers=headers)
    if not isinstance(data, dict) or "stargazers_count" not in data:
        return None
    return {
        "kind": "stars",
        "count": int(data["stargazers_count"]),
        "source": "GitHub",
        "url": str(data.get("html_url") or repo_url),
        "observed_on": observed_on,
    }


def match_topics_for_text(text: str, topics: list[dict[str, Any]], watchlist: dict[str, Any]) -> tuple[list[str], list[str]]:
    lowered = text.lower()
    matched_topics: list[str] = []
    matched_benchmarks: list[str] = []
    for bm in watchlist.get("priority_benchmarks", []):
        if bm.lower() in lowered:
            matched_benchmarks.append(bm)

    keyword_hints: dict[str, list[str]] = {
        "computer-use": ["computer use", "computer-use", "desktop agent", "os agent", "osworld", "appworld", "cross-app"],
        "multimodal-coding": ["image to code", "video to code", "code to video", "code2video", "code to image", "3d code", "manim", "svg", "blender", "cad", "tikz", "screenshot to code", "ui to code", "chart to code", "animation2code", "vibevideobench", "reelcodebench", "vedit-bench", "artifactsbench", "codingvbench", "design2code", "chartmimic"],
        "gui-agent": ["gui agent", "gui grounding", "mobile agent", "web agent", "ui grounding", "screen grounding", "androidworld", "browsergym", "webarena", "visualwebarena"],
        "env-scaling": ["environment synthesis", "synthetic environment", "mock app", "verifier generation", "verifiable environment", "gym", "sandbox", "rollout", "resettable", "task generation"],
        "rsi": ["self-improving", "self-improvement", "recursive self-improvement", "self-evolving", "skill evolution", "automated agent design", "darwin godel", "self-play"],
        "game-agent": ["game agent", "playtesting", "game benchmark", "minecraft", "starcraft", "nethack", "pokemon", "video game", "balrog", "role-playing", "persona simulation", "social simulation", "generative agents", "agent society", "social intelligence", "game master", "world director", "concordia", "sotopia", "coser", "oasis", "project sid", "agentsociety", "socioverse", "theory of mind"],
        "world-model": ["world model", "world modeling", "action world model", "latent world model", "semantic world model", "code world model", "social world model", "state transition", "environment simulator", "world simulator", "next-state", "gui world", "digital world", "mobile world", "trajectory to world", "code2world", "mobileworldbench", "worldprediction", "worldmodelbench", "ui-simulator", "mkd2world", "jepa", "lookahead", "socioverse", "concordia", "theory of mind"],
        "personal-agent": ["personal agent", "personal assistant", "personalized agent", "proactive assistant", "proactive agent", "personal computer", "long-term memory", "user preference", "implicit preference", "lifelong personalization", "contextual integrity", "privacy norm", "mypcbench", "apprenticebench", "longmemeval", "locomo", "personamem", "prefeval", "memoryagentbench", "toolsandbox", "privacylens", "jarvis-bench", "personatrail"],
        "continual-learning": ["continual learning", "lifelong learning", "online adaptation", "continual adaptation", "test-time training", "catastrophic forgetting", "continual rl", "plasticity", "apprenticebench", "acurl", "onboarding", "skill retention"],
    }
    for t in topics:
        tid = t.get("id", "")
        tname = t.get("name", "")
        hints = keyword_hints.get(tid, []) + [a.lower() for a in t.get("anchors", [])]
        if any(h in lowered for h in hints):
            matched_topics.append(tname)
    return matched_topics, matched_benchmarks


def score_taste_alignment(
    text: str,
    matched_topics: list[str],
    taste: dict[str, Any],
) -> tuple[list[str], int]:
    """Score candidate against profile/taste.json cross-topic sweet spots and seed papers."""
    if not taste:
        return [], 0
    lowered = text.lower()
    matched_set = set(matched_topics)
    hit_spots: list[str] = []
    score = 0

    for spot in taste.get("cross_topic_sweet_spots", []):
        kws = [str(k).lower() for k in spot.get("signal_keywords", []) if k]
        kw_hits = sum(1 for k in kws if k in lowered)
        spot_topics = set(spot.get("topics", []))
        topic_overlap = len(matched_set & spot_topics)
        if kw_hits >= 1 and (topic_overlap >= 1 or kw_hits >= 2):
            hit_spots.append(str(spot.get("name") or spot.get("id")))
            boost = int(spot.get("priority_boost", 1))
            # Extra bonus when a single paper genuinely spans 2+ topics in a sweet spot
            score += boost + min(kw_hits, 3) + (2 if topic_overlap >= 2 else 0)

    for seed in taste.get("seed_papers", []):
        sname = str(seed.get("name") or "").lower()
        if sname and len(sname) >= 4 and sname in lowered:
            score += 3 if seed.get("core_pillar") else 2

    # Extra Benchmark Spotlight boost for papers introducing/evaluating frontier benchmarks (especially Claude + GPT)
    is_bench_paper = ("benchmark" in lowered or "bench:" in lowered or "-bench" in lowered or "leaderboard" in lowered)
    has_frontier_labs = ("claude" in lowered and "gpt" in lowered) or ("anthropic" in lowered and "openai" in lowered)
    if is_bench_paper:
        score += 3 if has_frontier_labs else 1

    return hit_spots, score


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch fresh paper candidates driven by profile/topics.json & profile/taste.json.")
    parser.add_argument("--date", help="Target Beijing date YYYY-MM-DD (default: today Asia/Shanghai)")
    parser.add_argument("--days", type=int, default=14, help="Lookback window in days for fresh papers (default: 14)")
    parser.add_argument("--max-per-query", type=int, default=8, help="Max arXiv results per query (default: 8)")
    parser.add_argument("--hf-days", type=int, default=3, help="Days of HF Daily Papers to fetch (default: 3)")
    parser.add_argument("--skip-hf", action="store_true", help="Skip Hugging Face Daily Papers API")
    parser.add_argument("--skip-arxiv", action="store_true", help="Skip arXiv API")
    parser.add_argument("--enrich-limit", type=int, default=20, help="Max candidates to enrich via S2/OpenAlex/GitHub (0 disables)")
    parser.add_argument("--profile", type=Path, default=REPO_ROOT / "profile" / "topics.json")
    parser.add_argument("--watchlist", type=Path, default=REPO_ROOT / "profile" / "watchlist.json")
    parser.add_argument("--taste", type=Path, default=REPO_ROOT / "profile" / "taste.json")
    parser.add_argument("--issues-dir", type=Path, default=REPO_ROOT / "issues")
    parser.add_argument("--output", type=Path, required=True, help="Output candidates JSON path")
    args = parser.parse_args()

    target_date = dt.date.fromisoformat(args.date) if args.date else shanghai_today()
    cutoff_date = target_date - dt.timedelta(days=args.days)

    profile = json.loads(args.profile.read_text(encoding="utf-8"))
    watchlist = json.loads(args.watchlist.read_text(encoding="utf-8")) if args.watchlist.exists() else {}
    taste = json.loads(args.taste.read_text(encoding="utf-8")) if args.taste.exists() else {}
    topics: list[dict[str, Any]] = profile.get("topics", [])
    arch_ids, arch_titles, arch_urls = load_archive_index(args.issues_dir)

    candidates: dict[str, dict[str, Any]] = {}

    def merge_candidate(item: dict[str, Any], topic_name: str | None = None) -> None:
        cid = item["id"]
        if cid not in candidates:
            item["matched_topics"] = []
            candidates[cid] = item
        else:
            existing = candidates[cid]
            for src in item.get("sources", []):
                if src not in existing["sources"]:
                    existing["sources"].append(src)
            for repo in item.get("repo_urls", []):
                if repo.lower() not in {r.lower() for r in existing["repo_urls"]}:
                    existing["repo_urls"].append(repo)
            if "hf" in item and "hf" not in existing:
                existing["hf"] = item["hf"]
            if len(item.get("abstract", "")) > len(existing.get("abstract", "")):
                existing["abstract"] = item["abstract"]
        if topic_name and topic_name not in candidates[cid]["matched_topics"]:
            candidates[cid]["matched_topics"].append(topic_name)

    if not args.skip_arxiv:
        for t in topics:
            tname = t["name"]
            for q in t.get("arxiv_queries", []):
                print(f"[arxiv] {tname}: {q}", file=sys.stderr)
                rows = query_arxiv(q, max_results=args.max_per_query)
                for r in rows:
                    try:
                        pdate = dt.date.fromisoformat(r["published_on"])
                    except ValueError:
                        continue
                    if pdate < cutoff_date:
                        continue
                    merge_candidate(r, topic_name=tname)
                time.sleep(0.4)

    if not args.skip_hf:
        print(f"[hf] fetching {args.hf_days} day(s) ending {target_date.isoformat()}", file=sys.stderr)
        hf_rows = fetch_hf_daily_papers(target_date, lookback_days=args.hf_days)
        hf_rows.sort(key=lambda x: ((x.get("hf") or {}).get("votes") or 0), reverse=True)
        has_frontier_topic = any(t.get("id") == "frontier-radar" or t.get("name") == "前沿破圈" for t in topics)
        frontier_topic_name = next(
            (t["name"] for t in topics if t.get("id") == "frontier-radar" or t.get("name") == "前沿破圈"),
            "前沿破圈",
        )
        frontier_added = 0
        for r in hf_rows:
            matched, _ = match_topics_for_text(f"{r['title']} {r['abstract']}", topics, watchlist)
            core_matched = [m for m in matched if m != frontier_topic_name]
            if core_matched:
                for m_topic in core_matched:
                    merge_candidate(r, topic_name=m_topic)
            elif has_frontier_topic:
                votes = (r.get("hf") or {}).get("votes") or 0
                if frontier_added < 20 or votes >= 10:
                    r["frontier_explore"] = True
                    merge_candidate(r, topic_name=frontier_topic_name)
                    frontier_added += 1

    # Secondary topic tagging, benchmark detection, taste sweet-spot scoring, and archive dedup flags
    tier_rank = {t["name"]: (0 if t.get("priority") == "tier1" else 1) for t in topics}
    for c in candidates.values():
        full_text = f"{c['title']} {c['abstract']}"
        inferred_topics, matched_bms = match_topics_for_text(full_text, topics, watchlist)
        for mt in inferred_topics:
            if mt not in c["matched_topics"]:
                c["matched_topics"].append(mt)
        c["matched_benchmarks"] = matched_bms
        hit_spots, taste_score = score_taste_alignment(full_text, c["matched_topics"], taste)
        c["matched_sweet_spots"] = hit_spots
        c["taste_score"] = taste_score
        if "前沿破圈" in c["matched_topics"] or (c.get("taste_score", 0) == 0 and ((c.get("hf") or {}).get("votes") or 0) >= 8):
            c["frontier_explore"] = True
        else:
            c.setdefault("frontier_explore", False)
        c["already_archived"] = (
            c["id"].lower() in arch_ids
            or normalize_title(c["title"]) in arch_titles
            or c["url"] in arch_urls
        )
        c["top_tier"] = min((tier_rank.get(t, 2) for t in c["matched_topics"]), default=2)

    # Sort non-archived first, then cross-topic taste sweet-spot score, HF community traction, Tier 1, recency
    ordered = sorted(
        candidates.values(),
        key=lambda c: (
            1 if c["already_archived"] else 0,
            -(c.get("taste_score", 0)),
            -(((c.get("hf") or {}).get("votes") or 0) // 10),
            c["top_tier"],
            c.get("published_on", "") < (target_date - dt.timedelta(days=7)).isoformat(),
            -(len(c["matched_benchmarks"]) + (1 if c.get("repo_urls") else 0) + (1 if c.get("hf") else 0)),
        ),
    )

    if args.enrich_limit > 0:
        # Reserve ~30% of enrichment budget for off-seed frontier/trending candidates so taste_score never starves them
        unarchived = [c for c in ordered if not c["already_archived"]]
        explore_quota = max(5, int(args.enrich_limit * 0.3))
        explore_pool = sorted(
            [c for c in unarchived if c.get("frontier_explore") or "前沿破圈" in c.get("matched_topics", [])],
            key=lambda c: (-(((c.get("hf") or {}).get("votes") or 0)), -(1 if c.get("repo_urls") else 0), c.get("published_on", "")),
        )[:explore_quota]
        explore_ids = {c["id"] for c in explore_pool}
        exploit_pool = [c for c in unarchived if c["id"] not in explore_ids][: max(0, args.enrich_limit - len(explore_pool))]
        to_enrich = exploit_pool + explore_pool

        for c in to_enrich:
            signals: list[dict[str, Any]] = []
            hf = c.get("hf")
            if isinstance(hf, dict):
                if isinstance(hf.get("votes"), int):
                    signals.append(
                        {
                            "kind": "votes",
                            "count": hf["votes"],
                            "source": "Hugging Face Papers",
                            "url": hf["url"],
                            "observed_on": hf["observed_on"],
                        }
                    )
                if isinstance(hf.get("comments"), int) and hf["comments"] > 0:
                    signals.append(
                        {
                            "kind": "comments",
                            "count": hf["comments"],
                            "source": "Hugging Face Papers",
                            "url": hf["url"],
                            "observed_on": hf["observed_on"],
                        }
                    )
            if c.get("arxiv_id"):
                cit = enrich_best_citation(c["arxiv_id"], c.get("title", ""), target_date.isoformat())
                if cit:
                    signals.append(cit)
            if c.get("repo_urls"):
                gh = enrich_github(c["repo_urls"][0], target_date.isoformat())
                if gh:
                    signals.append(gh)
            c["prefetched_heat_signals"] = signals
            time.sleep(0.15)

    summary_by_topic: dict[str, int] = {t["name"]: 0 for t in topics}
    for c in ordered:
        if not c["already_archived"]:
            for mt in c["matched_topics"]:
                if mt in summary_by_topic:
                    summary_by_topic[mt] += 1

    sweet_spot_summary: dict[str, int] = {}
    for c in ordered:
        if not c["already_archived"]:
            for sp in c.get("matched_sweet_spots", []):
                sweet_spot_summary[sp] = sweet_spot_summary.get(sp, 0) + 1

    output_payload = {
        "generated_at": dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).isoformat(timespec="seconds"),
        "target_date": target_date.isoformat(),
        "window_days": args.days,
        "cutoff_date": cutoff_date.isoformat(),
        "total_candidates": len(ordered),
        "new_candidates": sum(1 for c in ordered if not c["already_archived"]),
        "summary_by_topic": summary_by_topic,
        "summary_by_sweet_spot": sweet_spot_summary,
        "candidates": ordered,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"Saved {output_payload['total_candidates']} candidates "
        f"({output_payload['new_candidates']} new) to {args.output}"
    )
    print("By topic (new):", json.dumps(summary_by_topic, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
