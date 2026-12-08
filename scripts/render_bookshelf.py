#!/usr/bin/env python3
"""Render Daily Paper archived JSON issues into a self-contained single-file HTML bookshelf,
or export an issue to the legacy bookshelf JSON format.

Zero external dependencies (Python 3.9+ stdlib only).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent

LANE_PREFIX = {
    "popular_backlist": "补读·高热老作",
    "award": "补读·顶会获奖",
    "supplement": "补读·专题补读",
}


def compute_heat_v1(heat: dict[str, Any]) -> tuple[int | None, int]:
    signals = heat.get("signals")
    if not isinstance(signals, list) or not signals:
        return None, 0
    citations: int | None = None
    votes: int | None = None
    comments: int | None = None
    stars: int | None = None
    for s in signals:
        kind = s.get("kind")
        cnt = s.get("count")
        if not isinstance(cnt, int) or isinstance(cnt, bool) or cnt < 0:
            continue
        if kind == "citations":
            citations = cnt if citations is None else max(citations, cnt)
        elif kind == "votes":
            votes = cnt if votes is None else max(votes, cnt)
        elif kind == "comments":
            comments = cnt if comments is None else max(comments, cnt)
        elif kind == "stars":
            stars = cnt if stars is None else max(stars, cnt)

    total = 0.0
    coverage = 0
    if citations is not None:
        total += citations * 3
        coverage += 1
    if votes is not None or comments is not None:
        total += max(votes or 0, (comments or 0) * 2)
        coverage += 1
    if stars is not None:
        total += stars * 0.1
        coverage += 1
    if coverage == 0:
        return None, 0
    return int(round(total)), coverage


def format_legacy_heat(paper: dict[str, Any], issue_date: str) -> str:
    heat = paper.get("heat") or {}
    signals = heat.get("signals") or []
    parts: list[str] = []
    kind_meta = {
        "citations": ("学术引用", "次"),
        "votes": ("社区讨论", "票"),
        "comments": ("社区讨论", "评"),
        "stars": ("仓库关注", "星"),
    }
    for s in signals:
        label, unit = kind_meta.get(s.get("kind", ""), ("其他", ""))
        approx = "约 " if s.get("approximate") else ""
        parts.append(
            f"{label} · {s['source']} {approx}{s['count']} {unit}（{s['observed_on']}） | {s['url']}"
        )
    if parts:
        line = "热度：" + "；".join(parts)
    else:
        line = f"热度：暂无可核验数据（{issue_date}）"
    award = paper.get("award")
    if isinstance(award, dict):
        line += (
            f"\n官方奖项：{award['venue']} {award['year']} {award['name']}（不计入热度） | {award['url']}"
        )
    return line


def to_legacy_issue(issue: dict[str, Any]) -> dict[str, Any]:
    issue_date = issue["date"]
    lead_id = issue["lead"]["paper_id"]
    lead_title = lead_id
    lead_url = ""
    for sec in issue.get("sections", []):
        for p in sec.get("papers", []):
            if p["id"] == lead_id:
                lead_title = p["title"]
                lead_url = p["url"]
                break

    lead_text = f"{lead_title} — {issue['lead']['reason']}"
    if issue["lead"].get("section_ref"):
        lead_text += f"（{issue['lead']['section_ref']}）"

    legacy_sections = []
    for sec in issue.get("sections", []):
        legacy_papers = []
        for p in sec.get("papers", []):
            blocks: list[str] = []
            if p.get("directions"):
                blocks.append("【方向：" + " / ".join(p["directions"]) + "】")
            intro_prefix = ""
            if p.get("lane") in LANE_PREFIX:
                intro_prefix = f"【{LANE_PREFIX[p['lane']]}】"
            blocks.append(f"导读：{intro_prefix}{p['intro']}")
            blocks.append(f"方法论：{p['method']}")
            blocks.append(f"实验结果：{p['results']}")
            blocks.append(format_legacy_heat(p, issue_date))
            legacy_papers.append(
                {
                    "title": p["title"],
                    "date": p["published_on"],
                    "url": p["url"],
                    "abstract": p["abstract_zh"],
                    "explain": "\n\n".join(blocks),
                    "limit": p["limitation"],
                }
            )
        legacy_sections.append(
            {
                "topic": sec["topic"],
                "note": sec.get("note", ""),
                "papers": legacy_papers,
            }
        )
    return {
        "date": issue_date,
        "lead": lead_text,
        "lead_url": lead_url,
        "sections": legacy_sections,
    }


HTML_TEMPLATE = r"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>研究论文书架 · Daily Paper</title>
  <style>
    :root {
      --bg: #f7f5ee;
      --surface: #fcfbf7;
      --surface-warm: #f2eee4;
      --surface-sage: #eff3ec;
      --surface-terra: #f2e8de;
      --ink: #22211e;
      --ink-2: #55524b;
      --ink-muted: #868075;
      --rule: #e6e1d5;
      --rule-strong: #d3ccb9;
      --sage: #2e5944;
      --sage-soft: #e7efe6;
      --terra: #8f4730;
      --terra-soft: #f5ebe3;
      --seal: #993e2e;
      --shelf-top: #a4805c;
      --shelf-bot: #8a6744;
      --serif: "Songti SC", "STSong", "Noto Serif SC", "Source Serif 4", "Iowan Old Style", Georgia, serif;
      --sans: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", "Noto Sans CJK SC", "Inter", sans-serif;
      --mono: ui-monospace, "SF Mono", "JetBrains Mono", Menlo, Consolas, monospace;

      /* 10 pastel Morandi book cover hues */
      --book-0: #dce5d7;
      --book-1: #ede3ce;
      --book-2: #dce3e8;
      --book-3: #eadad4;
      --book-4: #e4e0ef;
      --book-5: #ece5ce;
      --book-6: #d9e5dc;
      --book-7: #e8e0d7;
      --book-8: #dce8e7;
      --book-9: #efe0e5;
    }
    [data-theme="dark"] {
      --bg: #151513;
      --surface: #1c1b18;
      --surface-warm: #23211d;
      --surface-sage: #1c241e;
      --surface-terra: #28201b;
      --ink: #eae6dd;
      --ink-2: #bab4a7;
      --ink-muted: #847e73;
      --rule: #2b2924;
      --rule-strong: #3d3932;
      --sage: #8ab89f;
      --sage-soft: #1f2e25;
      --terra: #d98c72;
      --terra-soft: #2e221d;
      --seal: #cf7666;
      --shelf-top: #6e553c;
      --shelf-bot: #543f2a;

      --book-0: #283329;
      --book-1: #363024;
      --book-2: #262f36;
      --book-3: #362926;
      --book-4: #2d2a38;
      --book-5: #343023;
      --book-6: #243129;
      --book-7: #312c27;
      --book-8: #243232;
      --book-9: #35262b;
    }

    * { box-sizing: border-box; }
    html { scroll-behavior: smooth; }
    body {
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: var(--sans);
      font-size: 14.5px;
      line-height: 1.72;
      -webkit-font-smoothing: antialiased;
    }

    a {
      color: var(--sage);
      text-decoration: none;
      transition: color 0.15s ease, opacity 0.15s ease;
    }
    a:hover { opacity: 0.8; }

    /* Top quiet bar (sticky for instant global search) */
    .topbar {
      position: sticky;
      top: 0;
      z-index: 100;
      border-bottom: 1px solid var(--rule);
      background: var(--bg);
      backdrop-filter: blur(8px);
    }
    .topbar-inner {
      max-width: 1000px;
      margin: 0 auto;
      padding: 10px 24px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 14px;
      font-size: 0.84rem;
    }
    .topbar-brand {
      color: var(--sage);
      font-weight: 600;
      letter-spacing: 0.02em;
      white-space: nowrap;
    }
    .global-search-wrap {
      flex: 1 1 320px;
      max-width: 440px;
      position: relative;
      display: flex;
      align-items: center;
    }
    .global-search-icon {
      position: absolute;
      left: 10px;
      width: 14px;
      height: 14px;
      color: var(--ink-muted);
      pointer-events: none;
    }
    .global-search-input {
      width: 100%;
      font-family: var(--sans);
      font-size: 0.83rem;
      color: var(--ink);
      background: var(--surface);
      border: 1px solid var(--rule-strong);
      border-radius: 6px;
      padding: 6px 56px 6px 30px;
      outline: none;
      transition: border-color 0.15s ease, box-shadow 0.15s ease;
    }
    .global-search-input:focus {
      border-color: var(--sage);
      box-shadow: 0 0 0 2px var(--sage-soft);
    }
    .global-search-kbd {
      position: absolute;
      right: 8px;
      font-family: var(--mono);
      font-size: 0.68rem;
      color: var(--ink-muted);
      background: var(--surface-warm);
      border: 1px solid var(--rule-strong);
      border-radius: 3px;
      padding: 1px 5px;
      pointer-events: none;
    }
    .global-search-clear {
      position: absolute;
      right: 7px;
      display: none;
      align-items: center;
      justify-content: center;
      width: 20px;
      height: 20px;
      border: none;
      border-radius: 50%;
      background: var(--surface-warm);
      color: var(--ink-2);
      font-size: 0.85rem;
      line-height: 1;
      cursor: pointer;
    }
    .global-search-clear:hover { background: var(--rule-strong); color: var(--ink); }
    .global-search-wrap.has-query .global-search-kbd { display: none; }
    .global-search-wrap.has-query .global-search-clear { display: inline-flex; }
    .search-banner {
      display: none;
      margin-bottom: 18px;
      padding: 12px 16px;
      background: var(--surface);
      border: 1px solid var(--rule-strong);
      border-left: 3px solid var(--sage);
      border-radius: 4px;
      font-size: 0.84rem;
      color: var(--ink-2);
    }
    .search-banner.active { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; }
    .search-banner-info strong { color: var(--ink); }
    .search-banner-actions {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 6px;
    }
    .scope-btn {
      font-family: var(--sans);
      font-size: 0.77rem;
      color: var(--ink-2);
      background: var(--surface-warm);
      border: 1px solid var(--rule-strong);
      border-radius: 4px;
      padding: 3px 9px;
      cursor: pointer;
    }
    .scope-btn:hover { border-color: var(--sage); color: var(--ink); }
    .scope-btn.active {
      background: var(--sage-soft);
      border-color: var(--sage);
      color: var(--sage);
      font-weight: 600;
    }
    .search-results-list {
      grid-column: 1 / -1;
      max-width: 820px;
      width: 100%;
    }
    .search-topic-pill {
      display: inline-block;
      font-family: var(--sans);
      font-size: 0.71rem;
      font-weight: 600;
      padding: 1px 7px;
      border-radius: 3px;
      background: var(--sage-soft);
      color: var(--sage);
    }
    .issue-jump-btn {
      background: none;
      border: none;
      padding: 0;
      font-family: var(--mono);
      font-size: 0.73rem;
      color: var(--terra);
      cursor: pointer;
      border-bottom: 1px dashed rgba(143, 71, 48, 0.45);
    }
    .issue-jump-btn:hover { border-bottom-style: solid; opacity: 0.85; }
    mark.search-hl {
      background: rgba(217, 152, 62, 0.26);
      color: inherit;
      padding: 0 2px;
      border-radius: 2px;
    }
    :root[data-theme="dark"] mark.search-hl {
      background: rgba(217, 152, 62, 0.34);
    }
    .topbar-right {
      display: flex;
      align-items: center;
      gap: 10px;
      color: var(--ink-muted);
      font-size: 0.8rem;
    }
    .view-tabs {
      display: inline-flex;
      align-items: center;
      background: var(--surface-warm);
      border: 1px solid var(--rule-strong);
      border-radius: 5px;
      padding: 2px;
      gap: 2px;
    }
    .view-tab-btn {
      background: transparent;
      border: none;
      border-radius: 3.5px;
      padding: 3px 10px;
      font: inherit;
      font-size: 0.79rem;
      color: var(--ink-2);
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 5px;
      transition: all 0.15s ease;
    }
    .view-tab-btn:hover { color: var(--ink); }
    .view-tab-btn.active {
      background: var(--surface);
      color: var(--sage);
      font-weight: 600;
      box-shadow: 0 1px 2px rgba(0, 0, 0, 0.06);
    }
    .view-tab-btn .v-cnt {
      font-family: var(--mono);
      font-size: 0.72rem;
      padding: 0 5px;
      border-radius: 9px;
      background: var(--terra-soft);
      color: var(--terra);
      line-height: 1.45;
    }
    .view-tab-btn.active .v-cnt {
      background: var(--sage-soft);
      color: var(--sage);
    }
    .ghost-btn {
      background: none;
      border: none;
      padding: 2px 4px;
      font: inherit;
      color: var(--ink-muted);
      cursor: pointer;
    }
    .ghost-btn:hover { color: var(--ink); }

    .container {
      max-width: 1000px;
      margin: 0 auto;
      padding: 36px 24px 80px;
    }

    /* Hero Masthead with tilted square seal */
    .hero {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 20px;
      margin-bottom: 24px;
    }
    .hero-eyebrow {
      font-size: 0.82rem;
      font-weight: 600;
      color: var(--terra);
      letter-spacing: 0.06em;
      margin-bottom: 6px;
    }
    .hero-title {
      margin: 0;
      font-family: var(--serif);
      font-size: 2.35rem;
      font-weight: 700;
      letter-spacing: 0.04em;
      line-height: 1.18;
      color: var(--ink);
    }
    .hero-sub {
      margin: 10px 0 0;
      color: var(--ink-2);
      font-size: 0.9rem;
    }
    .seal-stamp {
      flex-shrink: 0;
      width: 48px;
      height: 48px;
      margin-top: 14px;
      border: 1.5px solid var(--seal);
      border-radius: 3px;
      padding: 2px;
      transform: rotate(-7deg);
      color: var(--seal);
      opacity: 0.86;
      user-select: none;
    }
    .seal-stamp-inner {
      width: 100%;
      height: 100%;
      border: 1px solid var(--seal);
      display: grid;
      grid-template-columns: 1fr 1fr;
      align-items: center;
      justify-items: center;
      font-family: var(--serif);
      font-size: 12px;
      font-weight: 700;
      line-height: 1.05;
      padding: 2px;
    }

    /* Archive Date Row */
    .archive-row {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 12px 0;
      border-top: 1px solid var(--rule);
      border-bottom: 1px solid var(--rule);
      margin-bottom: 22px;
      font-size: 0.84rem;
      color: var(--ink-2);
    }
    .archive-left, .archive-right {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
    }
    .paper-select, .paper-btn {
      font-family: var(--sans);
      font-size: 0.82rem;
      color: var(--ink);
      background: var(--surface);
      border: 1px solid var(--rule-strong);
      border-radius: 4px;
      padding: 5px 10px;
      cursor: pointer;
      transition: border-color 0.15s ease, background 0.15s ease;
    }
    .paper-select { font-family: var(--mono); font-size: 0.8rem; }
    .paper-btn:hover, .paper-select:hover { border-color: var(--ink-2); }
    .paper-btn:disabled { opacity: 0.42; cursor: not-allowed; }
    .archive-count {
      font-family: var(--mono);
      font-size: 0.82rem;
      color: var(--ink-2);
      margin-right: 4px;
    }

    /* Illustrated Pastel Bookshelf */
    .shelf-section { margin-bottom: 26px; }
    .shelf-caption {
      font-size: 0.8rem;
      color: var(--ink-muted);
      margin-bottom: 10px;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    .bookshelf-wrap {
      overflow-x: auto;
      padding-top: 10px;
      padding-bottom: 4px;
    }
    .books-row {
      display: grid;
      grid-template-columns: repeat(var(--book-cols, 10), minmax(82px, 1fr));
      gap: 8px;
      align-items: end;
      padding: 0 4px;
    }
    .book-cover {
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      height: 146px;
      padding: 11px 10px 10px 14px;
      border-radius: 3px 5px 2px 2px;
      border: 1px solid rgba(34, 33, 30, 0.1);
      color: var(--ink);
      position: relative;
      box-shadow:
        inset 6px 0 0 rgba(0, 0, 0, 0.045),
        inset 7px 0 0 rgba(255, 255, 255, 0.42),
        0 2px 5px rgba(38, 30, 20, 0.06);
      transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.22s ease;
      cursor: pointer;
    }
    .book-cover:hover {
      transform: translateY(-7px) rotate(-1deg);
      box-shadow:
        inset 6px 0 0 rgba(0, 0, 0, 0.05),
        inset 7px 0 0 rgba(255, 255, 255, 0.48),
        0 10px 18px rgba(45, 34, 22, 0.13);
      color: var(--ink);
      opacity: 1;
    }
    .book-cover.is-active {
      transform: translateY(-6px) rotate(-1.4deg);
      box-shadow:
        inset 6px 0 0 rgba(0, 0, 0, 0.06),
        inset 7px 0 0 rgba(255, 255, 255, 0.5),
        0 9px 16px rgba(45, 34, 22, 0.14);
    }
    .book-cover.c-0 { background: var(--book-0); }
    .book-cover.c-1 { background: var(--book-1); }
    .book-cover.c-2 { background: var(--book-2); }
    .book-cover.c-3 { background: var(--book-3); }
    .book-cover.c-4 { background: var(--book-4); }
    .book-cover.c-5 { background: var(--book-5); }
    .book-cover.c-6 { background: var(--book-6); }
    .book-cover.c-7 { background: var(--book-7); }
    .book-cover.c-8 { background: var(--book-8); }
    .book-cover.c-9 { background: var(--book-9); }

    .book-en {
      font-size: 0.69rem;
      line-height: 1.25;
      color: var(--ink-2);
      opacity: 0.82;
    }
    .book-zh {
      font-family: var(--serif);
      font-size: 1.04rem;
      font-weight: 700;
      line-height: 1.3;
      color: var(--ink);
      margin: 4px 0;
    }
    .book-foot {
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-size: 0.72rem;
      color: var(--ink-2);
      opacity: 0.85;
    }
    .book-tier-dot {
      width: 5px;
      height: 5px;
      border-radius: 50%;
      background: var(--sage);
      opacity: 0.75;
    }
    .shelf-plank {
      height: 6px;
      background: linear-gradient(180deg, var(--shelf-top) 0%, var(--shelf-bot) 100%);
      border-radius: 2px;
      box-shadow: 0 3px 8px rgba(74, 52, 30, 0.18);
      margin-top: 2px;
    }

    /* Lead Pick Card */
    .lead-box {
      background: var(--surface);
      border: 1px solid var(--rule);
      border-left: 3px solid var(--sage);
      border-radius: 3px;
      padding: 18px 22px;
      margin-bottom: 18px;
    }
    .lead-label {
      font-size: 0.78rem;
      font-weight: 600;
      color: var(--terra);
      margin-bottom: 6px;
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .lead-label .ref {
      font-weight: 400;
      color: var(--ink-muted);
      font-family: var(--mono);
      font-size: 0.74rem;
    }
    .lead-title {
      margin: 0 0 6px;
      font-family: var(--serif);
      font-size: 1.15rem;
      font-weight: 700;
      color: var(--ink);
      line-height: 1.38;
    }
    .lead-reason {
      margin: 0 0 12px;
      font-size: 0.89rem;
      color: var(--ink-2);
    }
    .lead-links {
      display: flex;
      flex-wrap: wrap;
      gap: 16px;
      font-size: 0.83rem;
    }
    .lead-links a {
      color: var(--sage);
      border-bottom: 1px solid var(--sage);
      padding-bottom: 1px;
    }

    /* Heat Formula Collapsible */
    details.heat-guide {
      margin-bottom: 16px;
      font-size: 0.83rem;
      color: var(--ink-2);
    }
    details.heat-guide summary {
      cursor: pointer;
      color: var(--sage);
      font-weight: 500;
      user-select: none;
      display: inline-block;
    }
    .heat-guide-body {
      margin-top: 8px;
      padding: 12px 16px;
      background: var(--surface);
      border: 1px solid var(--rule);
      border-radius: 4px;
      font-size: 0.82rem;
      color: var(--ink-2);
      line-height: 1.7;
    }
    .heat-guide-body code {
      font-family: var(--mono);
      font-size: 0.78rem;
      background: var(--surface-warm);
      padding: 1px 5px;
      border-radius: 3px;
    }

    /* Filter & Utility Strip */
    .filter-strip {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 28px;
    }
    .filter-pills {
      display: flex;
      flex-wrap: wrap;
      gap: 7px;
      align-items: center;
    }
    .f-pill {
      font-family: var(--sans);
      font-size: 0.81rem;
      color: var(--ink-2);
      background: var(--surface);
      border: 1px solid var(--rule-strong);
      border-radius: 4px;
      padding: 4px 10px;
      cursor: pointer;
      transition: all 0.15s ease;
    }
    .f-pill:hover { border-color: var(--sage); color: var(--ink); }
    .f-pill.active {
      background: var(--sage-soft);
      border-color: var(--sage);
      color: var(--sage);
      font-weight: 600;
    }
    .f-pill .cnt {
      font-family: var(--mono);
      font-size: 0.74rem;
      opacity: 0.75;
      margin-left: 4px;
    }
    .filter-tools {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
    }
    .tool-toggle {
      font-family: var(--sans);
      font-size: 0.79rem;
      color: var(--ink-2);
      background: transparent;
      border: 1px solid var(--rule-strong);
      border-radius: 4px;
      padding: 4px 9px;
      cursor: pointer;
    }
    .tool-toggle.active {
      background: var(--surface-warm);
      border-color: var(--ink-2);
      color: var(--ink);
    }
    .search-input {
      font-family: var(--sans);
      font-size: 0.82rem;
      color: var(--ink);
      background: var(--surface);
      border: 1px solid var(--rule-strong);
      border-radius: 4px;
      padding: 4px 10px;
      width: 175px;
      outline: none;
    }
    .search-input:focus { border-color: var(--sage); }

    /* 2-Column Editorial Grid */
    .topics-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 44px 48px;
      align-items: start;
    }

    section.topic-col {
      scroll-margin-top: 24px;
      min-width: 0;
    }
    .topic-eyebrow {
      font-size: 0.75rem;
      color: var(--ink-muted);
      letter-spacing: 0.02em;
    }
    .topic-title-row {
      display: flex;
      align-items: baseline;
      justify-content: space-between;
      gap: 10px;
      padding-bottom: 10px;
      border-bottom: 1px solid var(--rule-strong);
      margin-bottom: 12px;
    }
    .topic-h2 {
      margin: 2px 0 0;
      font-family: var(--serif);
      font-size: 1.38rem;
      font-weight: 700;
      color: var(--ink);
    }
    .topic-cnt {
      font-size: 0.82rem;
      color: var(--ink-muted);
      white-space: nowrap;
    }
    .topic-note {
      margin: 0 0 14px;
      font-size: 0.84rem;
      color: var(--ink-2);
      line-height: 1.65;
    }

    /* Lane Sub-group Ribbon */
    .lane-group { margin-bottom: 18px; }
    .lane-ribbon {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 5px 10px;
      margin-bottom: 6px;
      border-radius: 2px;
      font-size: 0.8rem;
      font-weight: 600;
      background: var(--surface-warm);
      border-left: 2.5px solid var(--sage);
      color: var(--ink);
    }
    .lane-ribbon.lane-backlist {
      background: var(--surface-terra);
      border-left-color: var(--terra);
      color: var(--terra);
    }
    .lane-ribbon.lane-award, .lane-ribbon.lane-supplement {
      background: var(--surface-warm);
      border-left-color: var(--ink-muted);
      color: var(--ink-2);
    }
    .lane-ribbon .l-cnt {
      font-weight: 400;
      color: var(--ink-muted);
      font-size: 0.76rem;
    }

    /* Paper Entry Row */
    article.paper-row {
      padding: 12px 0;
      border-bottom: 1px solid var(--rule);
      scroll-margin-top: 28px;
    }
    article.paper-row:last-child { border-bottom-color: var(--rule); }

    .row-meta-top {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      font-family: var(--mono);
      font-size: 0.75rem;
      color: var(--ink-muted);
      margin-bottom: 4px;
    }
    .meta-left {
      display: flex;
      align-items: center;
      gap: 7px;
      flex-wrap: wrap;
    }
    .tier-dot-txt {
      font-family: var(--sans);
      font-size: 0.72rem;
      color: var(--ink-muted);
    }
    .tier-dot-txt.deep { color: var(--sage); }

    .row-head {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 10px;
    }
    .row-head-actions {
      flex-shrink: 0;
      display: inline-flex;
      align-items: center;
      gap: 4px;
    }
    .star-quick-btn {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 26px;
      height: 24px;
      padding: 0;
      border-radius: 4px;
      border: 1px solid transparent;
      background: transparent;
      color: var(--ink-muted);
      font-size: 0.96rem;
      line-height: 1;
      cursor: pointer;
      transition: all 0.15s ease;
    }
    .star-quick-btn:hover {
      background: var(--surface-warm);
      border-color: var(--rule-strong);
      color: var(--terra);
    }
    .star-quick-btn.starred {
      color: var(--terra);
      background: var(--terra-soft);
      border-color: rgba(143, 71, 48, 0.22);
    }
    .fav-meta-bar {
      margin-top: 8px;
      padding: 7px 10px;
      background: var(--surface-warm);
      border-radius: 3px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
      font-size: 0.77rem;
      color: var(--ink-2);
    }
    .fav-topic-select {
      font-family: var(--sans);
      font-size: 0.76rem;
      color: var(--ink);
      background: var(--surface);
      border: 1px solid var(--rule-strong);
      border-radius: 3px;
      padding: 2px 6px;
      cursor: pointer;
    }
    .fav-note-input {
      flex: 1;
      min-width: 150px;
      font-family: var(--sans);
      font-size: 0.77rem;
      color: var(--ink);
      background: var(--surface);
      border: 1px solid var(--rule);
      border-radius: 3px;
      padding: 3px 8px;
      outline: none;
    }
    .fav-note-input:focus { border-color: var(--sage); }
    .fav-empty-box {
      grid-column: 1 / -1;
      text-align: center;
      padding: 48px 24px;
      background: var(--surface);
      border: 1px dashed var(--rule-strong);
      border-radius: 6px;
      color: var(--ink-2);
    }
    .fav-empty-box h3 {
      margin: 0 0 8px;
      font-family: var(--serif);
      font-size: 1.15rem;
      color: var(--ink);
    }
    .fav-empty-box p {
      margin: 0 0 18px;
      font-size: 0.87rem;
      color: var(--ink-muted);
    }
    .paper-title-btn {
      flex: 1;
      text-align: left;
      background: none;
      border: none;
      padding: 0;
      margin: 0;
      font-family: var(--sans);
      font-size: 0.96rem;
      font-weight: 650;
      line-height: 1.46;
      color: var(--ink);
      cursor: pointer;
    }
    .paper-title-btn:hover { color: var(--sage); }

    /* Flame Heat Button (matches reference screenshots!) */
    .heat-flame-btn {
      flex-shrink: 0;
      display: inline-flex;
      align-items: center;
      gap: 4px;
      padding: 3px 8px;
      border-radius: 4px;
      border: 1px solid transparent;
      background: transparent;
      font-family: var(--mono);
      font-size: 0.78rem;
      color: var(--ink-muted);
      cursor: pointer;
      transition: all 0.15s ease;
      line-height: 1.2;
    }
    .heat-flame-btn:hover {
      background: var(--surface-warm);
      border-color: var(--rule-strong);
    }
    .heat-flame-btn.has-heat {
      color: var(--terra);
    }
    .heat-flame-btn.is-hot, .heat-flame-btn.open {
      background: var(--terra-soft);
      border-color: rgba(143, 71, 48, 0.22);
      color: var(--terra);
      font-weight: 600;
    }
    .heat-flame-btn.no-heat.open {
      background: var(--surface-warm);
      border-color: var(--rule-strong);
      color: var(--ink-2);
    }
    .flame-svg {
      width: 13px;
      height: 13px;
      fill: none;
      stroke: currentColor;
      stroke-width: 1.7;
      stroke-linecap: round;
      stroke-linejoin: round;
    }

    /* Optional 1-2 line quiet intro preview under title */
    .row-intro-preview {
      margin: 6px 0 0;
      font-size: 0.84rem;
      color: var(--ink-2);
      line-height: 1.6;
    }
    body.compact-mode .row-intro-preview,
    article.paper-row.is-reading-open .row-intro-preview { display: none; }

    /* Inline Heat Breakdown Panel ("细分热度") */
    .heat-panel {
      display: none;
      margin-top: 10px;
      padding: 10px 12px;
      background: var(--surface-warm);
      border-radius: 3px;
      font-size: 0.8rem;
      color: var(--ink-2);
    }
    .heat-panel.open { display: block; }
    .heat-panel-head {
      display: flex;
      align-items: center;
      gap: 10px;
      margin-bottom: 7px;
      font-size: 0.78rem;
    }
    .heat-panel-head strong { color: var(--ink); font-weight: 600; }
    .heat-panel-head span { color: var(--ink-muted); }
    .scholar-shortcut {
      margin-left: auto;
      font-size: 0.75rem;
      color: var(--sage);
      border-bottom: 1px dashed var(--rule-strong);
      padding-bottom: 1px;
    }
    .scholar-shortcut:hover {
      border-bottom-color: var(--sage);
    }
    .heat-table {
      display: grid;
      grid-template-columns: 62px minmax(0, 1fr);
      gap: 5px 10px;
      align-items: baseline;
    }
    .ht-label { color: var(--ink-muted); font-size: 0.78rem; }
    .ht-val { color: var(--ink-2); font-size: 0.79rem; line-height: 1.5; }
    .ht-val a {
      color: var(--sage);
      text-decoration: underline;
      text-underline-offset: 2px;
    }
    .ht-miss { color: var(--ink-muted); }

    /* Full Reading Panel (opened on title click) */
    .reading-panel {
      display: none;
      margin-top: 12px;
    }
    .reading-panel.open { display: block; }

    .dir-line {
      font-size: 0.79rem;
      color: var(--ink-muted);
      margin-bottom: 8px;
    }
    .intro-callout {
      padding: 11px 14px;
      background: var(--surface-sage);
      border-left: 2.5px solid var(--sage);
      border-radius: 2px;
      margin-bottom: 14px;
    }
    .intro-callout-label {
      font-size: 0.78rem;
      font-weight: 700;
      color: var(--sage);
      margin-bottom: 4px;
    }
    .intro-callout p {
      margin: 0;
      font-size: 0.87rem;
      color: var(--ink);
      line-height: 1.68;
    }

    .read-block { margin-bottom: 13px; }
    .read-block-title {
      font-size: 0.79rem;
      font-weight: 700;
      color: var(--ink-2);
      margin-bottom: 3px;
    }
    .read-block p {
      margin: 0;
      font-size: 0.85rem;
      color: var(--ink-2);
      line-height: 1.72;
    }

    .read-footer {
      margin-top: 12px;
      padding-top: 10px;
      border-top: 1px dashed var(--rule-strong);
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      font-size: 0.79rem;
    }
    .read-tags {
      display: flex;
      flex-wrap: wrap;
      gap: 5px;
    }
    .r-tag {
      font-family: var(--mono);
      font-size: 0.71rem;
      color: var(--ink-muted);
      background: var(--surface-warm);
      padding: 1px 6px;
      border-radius: 3px;
    }
    .r-tag.warn { color: var(--terra); background: var(--terra-soft); }
    .r-tag.explore { color: var(--sage); background: var(--sage-soft); font-weight: 500; }
    .read-links {
      display: flex;
      align-items: center;
      gap: 12px;
    }
    .read-links a {
      color: var(--sage);
      border-bottom: 1px solid var(--sage);
      padding-bottom: 1px;
    }
    .star-inline {
      background: none;
      border: 1px solid var(--rule-strong);
      border-radius: 4px;
      padding: 2px 8px;
      font-size: 0.77rem;
      color: var(--ink-2);
      cursor: pointer;
    }
    .star-inline.starred {
      border-color: var(--terra);
      color: var(--terra);
      background: var(--terra-soft);
    }

    .empty-msg {
      padding: 12px 0;
      font-size: 0.84rem;
      color: var(--ink-muted);
    }

    /* Footer */
    footer.colophon {
      margin-top: 56px;
      padding-top: 16px;
      border-top: 1px solid var(--rule);
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      font-size: 0.79rem;
      color: var(--ink-muted);
    }
    .toast {
      position: fixed;
      bottom: 22px;
      right: 22px;
      background: var(--ink);
      color: var(--bg);
      padding: 8px 14px;
      border-radius: 5px;
      font-size: 0.82rem;
      opacity: 0;
      transform: translateY(8px);
      pointer-events: none;
      transition: all 0.2s ease;
      z-index: 200;
    }
    .toast.show { opacity: 1; transform: translateY(0); }

    @media (max-width: 820px) {
      .topbar-inner { flex-wrap: wrap; padding: 10px 14px; gap: 8px; }
      .global-search-wrap { order: 3; flex: 1 1 100%; max-width: none; }
      .topics-grid { grid-template-columns: 1fr; gap: 34px; }
      .hero-title { font-size: 1.85rem; }
      .container { padding: 24px 16px 64px; }
    }
  </style>
</head>
<body>
  <div class="topbar">
    <div class="topbar-inner">
      <a class="topbar-brand" href="#" id="brandHomeBtn">论文书架</a>
      <div class="global-search-wrap" id="globalSearchWrap">
        <svg class="global-search-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>
        <input class="global-search-input" id="globalSearchInput" type="search" placeholder="全库搜论文（如 frontier / osworld / 2611）…" aria-label="跨全部历史期号搜索论文" autocomplete="off" />
        <span class="global-search-kbd" aria-hidden="true">/</span>
        <button class="global-search-clear" id="globalSearchClearBtn" type="button" title="清空搜索" aria-label="清空搜索">×</button>
      </div>
      <div class="topbar-right">
        <div class="view-tabs" role="tablist" aria-label="书架视图切换">
          <button class="view-tab-btn active" id="tabDailyBtn" type="button" data-view="daily">每日书架</button>
          <button class="view-tab-btn" id="tabFavBtn" type="button" data-view="favorites">★ 我的收藏 <span class="v-cnt" id="navFavCount">0</span></button>
        </div>
        <button class="ghost-btn" id="themeBtn" type="button">深色</button>
      </div>
    </div>
  </div>

  <div class="container">
    <header class="hero">
      <div>
        <div class="hero-eyebrow" id="heroEyebrow">十个研究方向</div>
        <h1 class="hero-title" id="heroTitle">研究论文书架</h1>
        <p class="hero-sub" id="heroSub">先从书架选方向，再看近期新作、高热老作或获奖与专题补读。</p>
      </div>
      <div class="seal-stamp" aria-hidden="true">
        <div class="seal-stamp-inner" id="sealInner">
          <span>論</span><span>文</span>
          <span>書</span><span>架</span>
        </div>
      </div>
    </header>

    <div class="archive-row" id="dailyArchiveRow">
      <div class="archive-left">
        <span>归档日期</span>
        <select class="paper-select" id="dateSelect" aria-label="选择归档日期"></select>
        <button class="paper-btn" id="jumpDateBtn" type="button">查看</button>
      </div>
      <div class="archive-right">
        <span class="archive-count" id="issueCount">本期 0 篇</span>
        <button class="paper-btn" id="prevIssueBtn" type="button">较早一期</button>
        <button class="paper-btn" id="nextIssueBtn" type="button">较新一期</button>
      </div>
    </div>

    <div class="archive-row" id="favToolbarRow" style="display:none;">
      <div class="archive-left">
        <span class="archive-count" id="favSummaryText">共收藏 0 篇</span>
        <button class="paper-btn" id="backDailyBtn" type="button">← 返回每日书架</button>
      </div>
      <div class="archive-right">
        <button class="paper-btn" id="downloadFavJsonBtn" type="button" title="导出收藏与笔记为 JSON 备份">导出备份 JSON</button>
        <button class="paper-btn" id="importFavJsonBtn" type="button" title="从 JSON 备份恢复收藏">导入恢复</button>
        <input type="file" id="importFavFileInput" accept="application/json,.json" style="display:none;" />
      </div>
    </div>

    <section class="shelf-section" id="shelfSection">
      <div class="shelf-caption">
        <span id="shelfCaptionTitle">主题书架</span>
        <span id="shelfHint" style="font-size:0.75rem;">点击书脊直达栏目</span>
      </div>
      <div class="bookshelf-wrap">
        <div class="books-row" id="booksRow"></div>
        <div class="shelf-plank"></div>
      </div>
    </section>

    <div id="leadContainer"></div>

    <details class="heat-guide">
      <summary>热度怎么算？</summary>
      <div class="heat-guide-body">
        热度采用 <strong>Heat v1</strong>（仅计入已核验的一手数据，无封顶）：
        <code>总分 = 四舍五入( 学术引用 × 3 + max(社区投票 × 1, 社区评论 × 2) + 官方仓库星标 × 0.1 )</code>。
        学术引用由 <strong>Semantic Scholar / OpenAlex</strong> 双源择优（只取最可信的单一合并版本，不相加）；缺项不按 0 计入，仅标覆盖度（0/3–3/3）；真实的 0 正常显示；近期新作常处于冷启动期显示「—」。点击火焰数值可查看三维「细分热度」，并可一键跳转 <strong>Google Scholar</strong> 复核最新引用。
      </div>
    </details>

    <div class="search-banner" id="searchBanner"></div>

    <div class="filter-strip">
      <div class="filter-pills" id="filterPills"></div>
      <div class="filter-tools">
        <button class="tool-toggle active" id="introToggleBtn" type="button" title="切换是否直接显示导读预览">显示导读</button>
        <button class="tool-toggle" id="sortHeatBtn" type="button" title="按热度从高到低排序">热度 ↓</button>
        <button class="tool-toggle active" id="searchScopeBtn" type="button" title="切换搜索范围：跨全部历史期号 / 仅当前期">全库搜索</button>
        <input class="search-input" id="searchInput" type="search" placeholder="全库搜标题、导读、ID..." />
      </div>
    </div>

    <main class="topics-grid" id="topicsGrid"></main>

    <footer class="colophon">
      <span id="footerStats"></span>
      <div style="display:flex;align-items:center;gap:10px;">
        <button class="paper-btn" id="exportStarBtn" type="button">复制收藏反馈 JSONL</button>
        <span>Daily Paper Skill · Schema v1.1</span>
      </div>
    </footer>
  </div>

  <div class="toast" id="toast"></div>

  <script id="issues-data" type="application/json">__ISSUES_JSON__</script>
  <script id="seed-bookmarks-data" type="application/json">__BOOKMARKS_JSON__</script>
  <script>
    const ISSUES = JSON.parse(document.getElementById("issues-data").textContent);
    const SEED_BOOKMARKS = JSON.parse(document.getElementById("seed-bookmarks-data").textContent || "[]");

    const TOPIC_META = {
      "Computer Use": { en: "Computer Use", zh: "电脑操作" },
      "多模态编程": { en: "Multimodal Coding", zh: "多模态编程" },
      "GUI Agent": { en: "GUI Agents", zh: "GUI 智能体" },
      "环境规模化": { en: "Environment Scaling", zh: "环境规模化" },
      "递归自我改进": { en: "Self-Improvement", zh: "递归自我改进" },
      "游戏智能体": { en: "Game Agents", zh: "游戏智能体" },
      "游戏与社会角色": { en: "Game & Social RP", zh: "游戏与社会角色" },
      "World Model": { en: "World Model", zh: "世界模型" },
      "Personal Agent": { en: "Personal Agents", zh: "个人智能体" },
      "Continual Learning": { en: "Continual Learning", zh: "持续学习" },
      "前沿破圈": { en: "Frontier Radar", zh: "前沿破圈" },
    };

    const CANONICAL_TOPICS = [
      "Computer Use",
      "多模态编程",
      "GUI Agent",
      "环境规模化",
      "递归自我改进",
      "游戏与社会角色",
      "World Model",
      "Personal Agent",
      "Continual Learning",
      "前沿破圈",
    ];

    function canonicalTopic(topic) {
      if (topic === "游戏智能体") return "游戏与社会角色";
      return topic || "其他方向";
    }

    // Build global index across all archived issues so starred papers & global search resolve cleanly
    const PAPER_INDEX = {};
    const ALL_PAPERS_LIST = [];
    ISSUES.forEach((iss, issueIdx) => {
      for (const sec of (iss.sections || [])) {
        for (const p of (sec.papers || [])) {
          if (!PAPER_INDEX[p.id]) {
            const entry = {
              paper: p,
              topic: sec.topic,
              canonicalTopic: canonicalTopic(sec.topic),
              issueDate: iss.date,
              issueIdx,
            };
            PAPER_INDEX[p.id] = entry;
            ALL_PAPERS_LIST.push(entry);
          }
        }
      }
    });

    const STORAGE_KEY_STARS = "daily_paper_starred_v1";
    const STORAGE_KEY_REMOVED = "daily_paper_starred_removed_v1";
    const STORAGE_KEY_THEME = "daily_paper_theme_v1";

    let activeView = (location.hash === "#favorites") ? "favorites" : "daily";
    let currentIdx = 0;
    let activeFilter = "all";
    let activeSearchFilter = "all";
    let activeFavTopic = "all";
    let activeBookIdx = 0;
    let sortByHeat = false;
    let showIntroPreview = true;
    let searchScope = "all"; // "all" (cross-issue archive) or "issue" (current issue only)
    let searchQuery = (new URLSearchParams(location.search).get("q") || "").trim().toLowerCase();
    let starredMap = {};
    let removedSeedMap = {};
    try { starredMap = JSON.parse(localStorage.getItem(STORAGE_KEY_STARS) || "{}"); } catch {}
    try { removedSeedMap = JSON.parse(localStorage.getItem(STORAGE_KEY_REMOVED) || "{}"); } catch {}

    // Merge optional repo-synced bookmarks without overriding user's local edits/unstars
    if (Array.isArray(SEED_BOOKMARKS)) {
      for (const b of SEED_BOOKMARKS) {
        if (!b || !b.paper_id) continue;
        if (!starredMap[b.paper_id] && !removedSeedMap[b.paper_id]) {
          starredMap[b.paper_id] = {
            date: b.date || "",
            paper_id: b.paper_id,
            title: b.title || "",
            topic: canonicalTopic(b.topic || PAPER_INDEX[b.paper_id]?.canonicalTopic || ""),
            custom_topic: canonicalTopic(b.custom_topic || b.topic || PAPER_INDEX[b.paper_id]?.canonicalTopic || ""),
            starred_at: b.starred_at || b.date || "",
            verdict: b.verdict || "liked",
            note: b.note || "",
          };
        }
      }
    }

    // Backfill topic metadata for any legacy stars stored before categorized favorites
    for (const [pid, rec] of Object.entries(starredMap)) {
      const idxItem = PAPER_INDEX[pid];
      if (!rec.topic && idxItem) rec.topic = idxItem.canonicalTopic;
      if (!rec.custom_topic) rec.custom_topic = canonicalTopic(rec.topic || idxItem?.canonicalTopic || "其他方向");
      else rec.custom_topic = canonicalTopic(rec.custom_topic);
      if (!rec.date && idxItem) rec.date = idxItem.issueDate;
      if (!rec.title && idxItem) rec.title = idxItem.paper.title;
    }

    const dateSelect = document.getElementById("dateSelect");
    const prevIssueBtn = document.getElementById("prevIssueBtn");
    const nextIssueBtn = document.getElementById("nextIssueBtn");
    const introToggleBtn = document.getElementById("introToggleBtn");
    const sortHeatBtn = document.getElementById("sortHeatBtn");
    const searchScopeBtn = document.getElementById("searchScopeBtn");
    const searchInput = document.getElementById("searchInput");
    const globalSearchWrap = document.getElementById("globalSearchWrap");
    const globalSearchInput = document.getElementById("globalSearchInput");
    const globalSearchClearBtn = document.getElementById("globalSearchClearBtn");
    const searchBannerEl = document.getElementById("searchBanner");
    const themeBtn = document.getElementById("themeBtn");
    const toastEl = document.getElementById("toast");
    const tabDailyBtn = document.getElementById("tabDailyBtn");
    const tabFavBtn = document.getElementById("tabFavBtn");
    const navFavCount = document.getElementById("navFavCount");

    const FLAME_ICON = `<svg class="flame-svg" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3c.5 3.5-2.5 5.3-2.5 8.2a2.5 2.5 0 0 0 5 0c0-1.2-.5-2.2-1.2-3 2.7 1.3 4.7 4 4.7 7.1A6 6 0 0 1 6 15.3c0-3.5 2.4-6.3 6-12.3Z"/></svg>`;

    function showToast(msg) {
      toastEl.textContent = msg;
      toastEl.classList.add("show");
      clearTimeout(showToast._t);
      showToast._t = setTimeout(() => toastEl.classList.remove("show"), 2200);
    }

    function esc(s) {
      return String(s ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
    }

    function todayISO() {
      const d = new Date();
      return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
    }

    function analyzeHeat(heat) {
      const sigs = (heat && Array.isArray(heat.signals)) ? heat.signals : [];
      let citSig = null, voteSig = null, commSig = null, starSig = null;
      for (const s of sigs) {
        if (typeof s.count !== "number") continue;
        if (s.kind === "citations" && (!citSig || s.count > citSig.count)) citSig = s;
        if (s.kind === "votes" && (!voteSig || s.count > voteSig.count)) voteSig = s;
        if (s.kind === "comments" && (!commSig || s.count > commSig.count)) commSig = s;
        if (s.kind === "stars" && (!starSig || s.count > starSig.count)) starSig = s;
      }
      const citContrib = citSig ? citSig.count * 3 : null;
      let commContrib = null, primaryCommSig = null;
      if (voteSig || commSig) {
        const vScore = voteSig ? voteSig.count : 0;
        const cScore = commSig ? commSig.count * 2 : 0;
        if (cScore > vScore && commSig) { commContrib = cScore; primaryCommSig = commSig; }
        else { commContrib = vScore; primaryCommSig = voteSig || commSig; }
      }
      const starContrib = starSig ? starSig.count * 0.1 : null;
      let cov = 0, raw = 0;
      if (citContrib !== null) { raw += citContrib; cov++; }
      if (commContrib !== null) { raw += commContrib; cov++; }
      if (starContrib !== null) { raw += starContrib; cov++; }
      return {
        score: cov > 0 ? Math.round(raw) : null,
        coverage: cov,
        citSig, voteSig, commSig, primaryCommSig, starSig,
      };
    }

    function scholarUrl(paper) {
      return `https://scholar.google.com/scholar?q=${encodeURIComponent('"' + (paper.title || "") + '"')}`;
    }

    function renderHeatTableHtml(paper) {
      const h = analyzeHeat(paper.heat);
      const citHtml = h.citSig
        ? `<a href="${esc(h.citSig.url)}" target="_blank" rel="noopener">学术引用 · ${esc(h.citSig.source)} ${h.citSig.approximate ? "约 " : ""}${h.citSig.count.toLocaleString()} 次（${esc(h.citSig.observed_on)}）</a>`
        : `<span class="ht-miss">暂无可核验数据</span>`;

      let commHtml = `<span class="ht-miss">暂无可核验数据</span>`;
      if (h.primaryCommSig) {
        const parts = [];
        if (h.voteSig) parts.push(`${h.voteSig.count} 票`);
        if (h.commSig) parts.push(`${h.commSig.count} 评`);
        commHtml = `<a href="${esc(h.primaryCommSig.url)}" target="_blank" rel="noopener">社区讨论 · ${esc(h.primaryCommSig.source)} ${parts.join(" / ")}（${esc(h.primaryCommSig.observed_on)}）</a>`;
      }

      const starHtml = h.starSig
        ? `<a href="${esc(h.starSig.url)}" target="_blank" rel="noopener">仓库关注 · ${esc(h.starSig.source)} ${h.starSig.approximate ? "约 " : ""}${h.starSig.count.toLocaleString()} 星（${esc(h.starSig.observed_on)}）</a>`
        : `<span class="ht-miss">暂无可核验数据</span>`;

      const awardLine = paper.award
        ? `<div class="ht-label">官方奖项</div><div class="ht-val"><a href="${esc(paper.award.url)}" target="_blank" rel="noopener">${esc(paper.award.venue)} ${paper.award.year} · ${esc(paper.award.name)}（不计入热度）</a></div>`
        : "";

      return `
        <div class="heat-panel-head">
          <strong>细分热度</strong>
          <span>已核实 ${h.coverage}/3 项</span>
          <a class="scholar-shortcut" href="${esc(scholarUrl(paper))}" target="_blank" rel="noopener" title="在 Google Scholar 复核最新引用">Google Scholar ↗</a>
        </div>
        <div class="heat-table">
          <div class="ht-label">学术引用</div><div class="ht-val">${citHtml}</div>
          <div class="ht-label">社区讨论</div><div class="ht-val">${commHtml}</div>
          <div class="ht-label">仓库关注</div><div class="ht-val">${starHtml}</div>
          ${awardLine}
        </div>`;
    }

    function isFrontierPaper(paper, secTopic) {
      return secTopic === "前沿破圈" || (Array.isArray(paper.tags) && paper.tags.includes("frontier-explore"));
    }

    function isBenchmarkPaper(paper) {
      const tags = Array.isArray(paper.tags) ? paper.tags : [];
      if (tags.includes("benchmark") || tags.includes("frontier-bench")) return true;
      const t = String(paper.title || "").toLowerCase();
      return /\bbench\b|bench\b|benchmark|eval\b/.test(t);
    }

    function parseSearchTokens(q) {
      return String(q || "").trim().toLowerCase().split(/\s+/).filter(Boolean);
    }

    function escapeRegExp(s) {
      return String(s).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    }

    function highlightText(rawText, query) {
      const safe = esc(rawText || "");
      const tokens = parseSearchTokens(query);
      if (!tokens.length || !safe) return safe;
      const uniq = [...new Set(tokens.filter(t => t.length >= 1))].sort((a, b) => b.length - a.length);
      if (!uniq.length) return safe;
      const re = new RegExp(`(${uniq.map(escapeRegExp).join("|")})`, "gi");
      return safe.replace(re, '<mark class="search-hl">$1</mark>');
    }

    function scorePaperMatch(paper, metaInfo, query) {
      const tokens = parseSearchTokens(query);
      if (!tokens.length) return 1;
      const title = String(paper.title || "").toLowerCase();
      const titleCompact = title.replace(/[\s\-_:]+/g, "");
      const idStr = String(paper.id || "").toLowerCase();
      const authors = String(paper.authors_or_org || "").toLowerCase();
      const tags = (paper.tags || []).join(" ").toLowerCase();
      const dirs = (paper.directions || []).join(" ").toLowerCase();
      const intro = String(paper.intro || "").toLowerCase();
      const body = [paper.abstract_zh, paper.method, paper.results, paper.limitation].join(" ").toLowerCase();
      const extra = String(metaInfo || "").toLowerCase();
      const fullHay = `${title} ${idStr} ${authors} ${tags} ${dirs} ${intro} ${body} ${extra}`;
      const fullCompact = fullHay.replace(/[\s\-_:]+/g, "");

      const fullQuery = tokens.join(" ");
      const compactQuery = tokens.join("");
      for (const tok of tokens) {
        if (!fullHay.includes(tok) && !fullCompact.includes(tok)) return 0;
      }

      let score = 0;
      if (title.includes(fullQuery) || (compactQuery.length >= 3 && titleCompact.includes(compactQuery))) score += 120;
      for (const tok of tokens) {
        if (title.includes(tok)) score += 40;
        else if (titleCompact.includes(tok)) score += 32;
        if (idStr.includes(tok) || tags.includes(tok) || authors.includes(tok)) score += 22;
        if (dirs.includes(tok) || extra.includes(tok)) score += 14;
        if (intro.includes(tok)) score += 12;
        if (body.includes(tok)) score += 5;
      }
      return score;
    }

    function matchesSearch(paper, extraText) {
      if (!searchQuery) return true;
      return scorePaperMatch(paper, extraText, searchQuery) > 0;
    }

    function syncSearchUI() {
      if (globalSearchInput.value !== searchQuery && document.activeElement !== globalSearchInput) {
        globalSearchInput.value = searchQuery;
      }
      if (searchInput.value !== searchQuery && document.activeElement !== searchInput) {
        searchInput.value = searchQuery;
      }
      globalSearchWrap.classList.toggle("has-query", !!searchQuery);
      searchScopeBtn.classList.toggle("active", searchScope === "all");
      searchScopeBtn.textContent = searchScope === "all" ? "全库搜索" : "仅本期";
    }

    function setSearchQuery(nextVal, opts) {
      const o = opts || {};
      searchQuery = String(nextVal || "").trim().toLowerCase();
      if (o.forceAllScope) searchScope = "all";
      if (o.switchToDaily && activeView !== "daily" && searchQuery) {
        activeView = "daily";
        if (location.hash === "#favorites") {
          history.replaceState(null, "", location.pathname + location.search);
        }
      }
      if (!searchQuery) activeSearchFilter = "all";
      syncSearchUI();
      render();
    }

    function matchesFilter(paper, secTopic) {
      if (activeFilter === "fresh" && paper.lane !== "fresh") return false;
      if (activeFilter === "backlist" && paper.lane !== "popular_backlist") return false;
      if (activeFilter === "award_supp" && paper.lane !== "award" && paper.lane !== "supplement") return false;
      if (activeFilter === "deep" && (paper.reading_tier || "deep") !== "deep") return false;
      if (activeFilter === "benchmark" && !isBenchmarkPaper(paper)) return false;
      if (activeFilter === "explore" && !isFrontierPaper(paper, secTopic)) return false;
      if (activeFilter === "starred" && !starredMap[paper.id]) return false;
      return matchesSearch(paper, starredMap[paper.id]?.note || "");
    }

    function saveStars() {
      try { localStorage.setItem(STORAGE_KEY_STARS, JSON.stringify(starredMap)); } catch {}
      try { localStorage.setItem(STORAGE_KEY_REMOVED, JSON.stringify(removedSeedMap)); } catch {}
    }

    function updateStarCountsUI() {
      const totalStars = Object.keys(starredMap).length;
      navFavCount.textContent = String(totalStars);
      if (activeView === "daily") {
        const issue = ISSUES[currentIdx];
        if (issue) {
          let curCnt = 0;
          for (const sec of issue.sections) {
            for (const p of sec.papers) if (starredMap[p.id]) curCnt++;
          }
          const pill = document.querySelector('button[data-filter="starred"] .cnt');
          if (pill) pill.textContent = String(curCnt);
        }
      }
    }

    function setView(view) {
      activeView = view === "favorites" ? "favorites" : "daily";
      tabDailyBtn.classList.toggle("active", activeView === "daily");
      tabFavBtn.classList.toggle("active", activeView === "favorites");
      if (activeView === "favorites") {
        if (location.hash !== "#favorites") history.replaceState(null, "", "#favorites");
      } else if (location.hash === "#favorites") {
        history.replaceState(null, "", location.pathname + location.search);
      }
      render();
      window.scrollTo({ top: 0, behavior: "smooth" });
    }

    function renderPaperRowHtml(p, opts) {
      const { secTopic, issueDate, issueIdx, isFavView, isSearchView, favRec } = opts;
      const h = analyzeHeat(p.heat);
      const scoreText = h.score === null ? "—" : h.score.toLocaleString();
      const flameCls = h.score === null ? "no-heat" : (h.score >= 50 ? "has-heat is-hot" : "has-heat");
      const tier = p.reading_tier || "deep";
      const isStarred = !!starredMap[p.id];
      const dirLine = (p.directions && p.directions.length)
        ? `<div class="dir-line">【方向：${esc(p.directions.join(" / "))}】</div>`
        : "";
      const tagsHtml = (p.tags || []).map(t => {
        const w = (t === "offline-only" || t === "no-code-yet")
          ? " warn"
          : ((t === "frontier-explore" || t === "frontier-bench" || t === "benchmark") ? " explore" : "");
        return `<span class="r-tag${w}">${esc(t)}</span>`;
      }).join("");
      const backlistHtml = (p.backlist_evidence && p.backlist_evidence.length)
        ? `<div class="read-block"><div class="read-block-title">高热老作入选依据</div><p>${p.backlist_evidence.map(e => `${esc(e.summary)}（<a href="${esc(e.url)}" target="_blank" rel="noopener">核验 ↗</a>）`).join("；")}</p></div>`
        : "";

      let favMetaBar = "";
      if (isFavView && favRec) {
        const curTopic = canonicalTopic(favRec.custom_topic || secTopic);
        const topicOpts = [...CANONICAL_TOPICS];
        if (!topicOpts.includes(curTopic)) topicOpts.push(curTopic);
        favMetaBar = `
          <div class="fav-meta-bar">
            <span>归类</span>
            <select class="fav-topic-select" data-fav-topic-id="${esc(p.id)}" aria-label="调整收藏方向">
              ${topicOpts.map(t => `<option value="${esc(t)}" ${t === curTopic ? "selected" : ""}>${esc(TOPIC_META[t]?.zh || t)}</option>`).join("")}
            </select>
            <input class="fav-note-input" type="text" data-fav-note-id="${esc(p.id)}" value="${esc(favRec.note || "")}" placeholder="记一句灵感或备注..." />
          </div>`;
      }

      const topicBadgeHtml = isSearchView
        ? `<span class="search-topic-pill">${esc(TOPIC_META[canonicalTopic(secTopic)]?.zh || secTopic)}</span>`
        : "";
      const metaIssueTag = (isFavView || isSearchView) && issueDate
        ? (typeof issueIdx === "number"
            ? `<button class="issue-jump-btn" type="button" data-jump-issue-idx="${issueIdx}" data-jump-paper-id="${esc(p.id)}" title="跳转到该期书架并展开">收自 ${esc(issueDate)} ↗</button>`
            : `<span class="tier-dot-txt">· 收自 ${esc(issueDate)}</span>`)
        : "";
      const titleHtml = searchQuery ? highlightText(p.title, searchQuery) : esc(p.title);
      const introHtml = searchQuery ? highlightText(p.intro || "", searchQuery) : esc(p.intro || "");

      return `
        <article class="paper-row" id="paper-${esc(p.id)}">
          <div class="row-meta-top">
            <div class="meta-left">
              ${topicBadgeHtml}
              <span>${esc(p.published_on || "")}</span>
              <span class="tier-dot-txt ${tier}">· ${tier === "deep" ? "精读" : "速览"}</span>
              ${metaIssueTag}
            </div>
          </div>
          <div class="row-head">
            <button class="paper-title-btn" type="button" data-toggle-read="${esc(p.id)}">${titleHtml}</button>
            <div class="row-head-actions">
              <button class="star-quick-btn ${isStarred ? "starred" : ""}" type="button" data-star-id="${esc(p.id)}" data-star-title="${esc(p.title)}" data-star-topic="${esc(secTopic)}" data-star-date="${esc(issueDate || "")}" title="${isStarred ? "已收藏（点击取消）" : "收藏到我的书架"}" aria-label="${isStarred ? "取消收藏" : "收藏论文"}">${isStarred ? "★" : "☆"}</button>
              <button class="heat-flame-btn ${flameCls}" type="button" data-toggle-heat="${esc(p.id)}" title="点击查看三维细分热度">
                ${FLAME_ICON}<span>${scoreText}</span>
              </button>
            </div>
          </div>
          <p class="row-intro-preview">${introHtml}</p>
          ${favMetaBar}

          <div class="heat-panel" id="heat-${esc(p.id)}">
            ${renderHeatTableHtml(p)}
          </div>

          <div class="reading-panel" id="read-${esc(p.id)}">
            ${dirLine}
            <div class="intro-callout">
              <div class="intro-callout-label">导读</div>
              <p>${esc(p.intro || "")}</p>
            </div>
            ${p.abstract_zh ? `<div class="read-block"><div class="read-block-title">摘要译述</div><p>${esc(p.abstract_zh)}</p></div>` : ""}
            ${p.method ? `<div class="read-block"><div class="read-block-title">方法论</div><p>${esc(p.method)}</p></div>` : ""}
            ${p.results ? `<div class="read-block"><div class="read-block-title">实验结果</div><p>${esc(p.results)}</p></div>` : ""}
            ${p.limitation ? `<div class="read-block"><div class="read-block-title">关键局限</div><p>${esc(p.limitation)}</p></div>` : ""}
            ${backlistHtml}
            <div class="read-footer">
              <div class="read-tags">${tagsHtml}</div>
              <div class="read-links">
                <button class="star-inline ${isStarred ? "starred" : ""}" type="button" data-star-id="${esc(p.id)}" data-star-title="${esc(p.title)}" data-star-topic="${esc(secTopic)}" data-star-date="${esc(issueDate || "")}">${isStarred ? "★ 已收藏" : "☆ 收藏"}</button>
                ${p.url ? `<a href="${esc(p.url)}" target="_blank" rel="noopener">直接读原文 ↗</a>` : ""}
                <a href="${esc(scholarUrl(p))}" target="_blank" rel="noopener">Google Scholar ↗</a>
                ${p.repo_url ? `<a href="${esc(p.repo_url)}" target="_blank" rel="noopener">代码仓库 ↗</a>` : ""}
              </div>
            </div>
          </div>
        </article>`;
    }

    function renderFavorites() {
      document.getElementById("dailyArchiveRow").style.display = "none";
      document.getElementById("favToolbarRow").style.display = "";
      document.getElementById("leadContainer").innerHTML = "";

      const entries = Object.entries(starredMap).map(([pid, rec]) => {
        const idx = PAPER_INDEX[pid];
        const topic = canonicalTopic(rec.custom_topic || rec.topic || idx?.canonicalTopic || "其他方向");
        const paper = idx ? idx.paper : {
          id: pid,
          title: rec.title || pid,
          published_on: rec.date || "",
          url: rec.url || (pid.startsWith("arxiv:") ? `https://arxiv.org/abs/${pid.slice(6)}` : ""),
          lane: "fresh",
          reading_tier: "deep",
          intro: rec.intro || "该条收藏来自本地备份记录，未在当前已归档期号中找到全文快照。",
          abstract_zh: "",
          method: "",
          results: "",
          limitation: "",
          heat: { unavailable: "本地备份条目" },
        };
        return {
          pid,
          rec,
          topic,
          paper,
          issueDate: idx?.issueDate || rec.date || "",
          starredAt: rec.starred_at || rec.date || "",
        };
      });

      // Group all starred entries by canonical topic
      const grouped = new Map();
      for (const t of CANONICAL_TOPICS) grouped.set(t, []);
      for (const item of entries) {
        if (!grouped.has(item.topic)) grouped.set(item.topic, []);
        grouped.get(item.topic).push(item);
      }
      const nonEmptyGroups = [...grouped.entries()].filter(([, arr]) => arr.length > 0);

      document.getElementById("heroEyebrow").textContent = "个人精选 · 跨期永久汇总";
      document.getElementById("heroTitle").textContent = "我的收藏书架";
      document.getElementById("heroSub").textContent = "跨全部历史期号自动汇总并按研究方向分架陈列；支持随时调整归类、记阅读备注与导出备份。";
      document.getElementById("sealInner").innerHTML = "<span>珍</span><span>藏</span><span>書</span><span>架</span>";
      document.getElementById("favSummaryText").textContent = `共收藏 ${entries.length} 篇 · 覆盖 ${nonEmptyGroups.length} 个方向`;
      document.getElementById("shelfCaptionTitle").textContent = "收藏方向书架";
      document.getElementById("shelfHint").textContent = nonEmptyGroups.length ? "点击书脊筛选或直达该方向" : "在每日书架点 ☆ 即可收藏";

      if (activeFavTopic !== "all" && !nonEmptyGroups.some(([t]) => t === activeFavTopic)) {
        activeFavTopic = "all";
      }

      const shelfSection = document.getElementById("shelfSection");
      const booksRowEl = document.getElementById("booksRow");
      if (nonEmptyGroups.length > 0) {
        shelfSection.style.display = "";
        booksRowEl.style.setProperty("--book-cols", String(Math.min(Math.max(nonEmptyGroups.length, 4), 10)));
        booksRowEl.innerHTML = nonEmptyGroups.map(([topic, arr]) => {
          const meta = TOPIC_META[topic] || { en: topic, zh: topic };
          const colorIdx = CANONICAL_TOPICS.indexOf(topic);
          const cIdx = colorIdx >= 0 ? colorIdx : 0;
          const isAct = activeFavTopic === topic;
          return `
            <a class="book-cover c-${cIdx % 10} ${isAct ? "is-active" : ""}" href="#fav-topic-${cIdx}" data-fav-book-topic="${esc(topic)}">
              <div class="book-en">${esc(meta.en)}</div>
              <div class="book-zh">${esc(meta.zh)}</div>
              <div class="book-foot">
                <span>${arr.length} 篇收藏</span>
                <span class="book-tier-dot" title="已收藏方向"></span>
              </div>
            </a>`;
        }).join("");
      } else {
        shelfSection.style.display = "none";
      }

      // Direction filter pills
      const pillDefs = [
        { key: "all", label: "全部方向", cnt: entries.length },
        ...nonEmptyGroups.map(([topic, arr]) => ({
          key: topic,
          label: TOPIC_META[topic]?.zh || topic,
          cnt: arr.length,
        })),
      ];
      document.getElementById("filterPills").innerHTML = pillDefs.map(p => `
        <button class="f-pill ${activeFavTopic === p.key ? "active" : ""}" data-fav-filter="${esc(p.key)}" type="button">
          ${esc(p.label)}<span class="cnt">${p.cnt}</span>
        </button>`).join("");

      const gridEl = document.getElementById("topicsGrid");
      if (entries.length === 0) {
        gridEl.innerHTML = `
          <div class="fav-empty-box">
            <h3>收藏书架还是空的</h3>
            <p>在「每日书架」浏览时，点击任意论文标题右侧的 <strong>☆</strong> 即可一键收入这里，并自动按研究方向归架。</p>
            <button class="paper-btn" id="emptyGoDailyBtn" type="button">去每日书架逛逛</button>
          </div>`;
        document.getElementById("footerStats").textContent = `我的收藏书架：0 篇 · 书架共归档 ${ISSUES.length} 期`;
        return;
      }

      const displayGroups = activeFavTopic === "all"
        ? nonEmptyGroups
        : nonEmptyGroups.filter(([t]) => t === activeFavTopic);

      let visibleTotal = 0;
      const gridHtml = displayGroups.map(([topic, arr]) => {
        const meta = TOPIC_META[topic] || { en: topic, zh: topic };
        const colorIdx = CANONICAL_TOPICS.indexOf(topic);
        let filtered = arr.filter(item => matchesSearch(item.paper, `${item.rec.note || ""} ${topic}`));
        if (sortByHeat) {
          filtered = [...filtered].sort((a, b) => (analyzeHeat(b.paper.heat).score ?? -1) - (analyzeHeat(a.paper.heat).score ?? -1));
        } else {
          filtered = [...filtered].sort((a, b) => String(b.starredAt || b.issueDate).localeCompare(String(a.starredAt || a.issueDate)));
        }
        visibleTotal += filtered.length;

        return `
          <section class="topic-col" id="fav-topic-${colorIdx >= 0 ? colorIdx : 0}">
            <div class="topic-eyebrow">${esc(meta.en)}</div>
            <div class="topic-title-row">
              <h2 class="topic-h2">${esc(meta.zh)}</h2>
              <span class="topic-cnt">${filtered.length} 篇</span>
            </div>
            ${filtered.length
              ? filtered.map(item => renderPaperRowHtml(item.paper, {
                  secTopic: topic,
                  issueDate: item.issueDate,
                  issueIdx: PAPER_INDEX[item.pid]?.issueIdx,
                  isFavView: true,
                  favRec: item.rec,
                })).join("")
              : `<div class="empty-msg">当前搜索条件下该方向暂无收藏。</div>`}
          </section>`;
      }).join("");

      if (searchQuery) {
        searchBannerEl.className = "search-banner active";
        searchBannerEl.innerHTML = `
          <div class="search-banner-info">
            正在「我的收藏」中搜索 <strong>“${esc(searchQuery)}”</strong>，命中 <strong>${visibleTotal}</strong> 篇
          </div>
          <div class="search-banner-actions">
            <button class="scope-btn" type="button" data-banner-action="search-all">改为全库搜索（全部 ${ISSUES.length} 期）</button>
            <button class="scope-btn" type="button" data-banner-action="clear-search">清空搜索</button>
          </div>`;
      } else {
        searchBannerEl.className = "search-banner";
        searchBannerEl.innerHTML = "";
      }

      gridEl.innerHTML = gridHtml || `<div class="empty-msg">未找到匹配的收藏论文。</div>`;
      document.getElementById("footerStats").textContent =
        `收藏书架当前显示 ${visibleTotal} / ${entries.length} 篇（覆盖 ${nonEmptyGroups.length} 个方向）· 数据保存在当前浏览器，支持上方导出备份`;
    }

    function renderGlobalSearch() {
      const issue = ISSUES[currentIdx];
      document.getElementById("dailyArchiveRow").style.display = "none";
      document.getElementById("favToolbarRow").style.display = "none";
      document.getElementById("shelfSection").style.display = "none";
      document.getElementById("leadContainer").innerHTML = "";
      document.getElementById("heroEyebrow").textContent = `全库检索 · 覆盖全部 ${ISSUES.length} 期`;
      document.getElementById("heroTitle").textContent = "跨期论文搜索";
      document.getElementById("heroSub").textContent = "在全部历史归档的标题、导读、摘要、方法、实验结果、标签、arXiv ID 与个人备注中实时模糊匹配，按标题命中优先排序。";
      document.getElementById("sealInner").innerHTML = "<span>全</span><span>庫</span><span>檢</span><span>索</span>";

      const scored = [];
      for (const item of ALL_PAPERS_LIST) {
        const extra = `${item.topic} ${TOPIC_META[item.canonicalTopic]?.zh || ""} ${item.issueDate} ${starredMap[item.paper.id]?.note || ""}`;
        const score = scorePaperMatch(item.paper, extra, searchQuery);
        if (score > 0) scored.push({ ...item, score });
      }

      const benchCnt = scored.filter(x => isBenchmarkPaper(x.paper)).length;
      const deepCnt = scored.filter(x => (x.paper.reading_tier || "deep") === "deep").length;
      const starCnt = scored.filter(x => starredMap[x.paper.id]).length;
      const topicCounts = new Map();
      for (const x of scored) {
        topicCounts.set(x.canonicalTopic, (topicCounts.get(x.canonicalTopic) || 0) + 1);
      }
      const topicPills = [...topicCounts.entries()]
        .sort((a, b) => b[1] - a[1])
        .map(([t, cnt]) => ({ key: `topic:${t}`, label: TOPIC_META[t]?.zh || t, cnt }));

      const pillDefs = [
        { key: "all", label: "全部命中", cnt: scored.length },
        ...(benchCnt > 0 ? [{ key: "benchmark", label: "Benchmark", cnt: benchCnt }] : []),
        ...(deepCnt > 0 ? [{ key: "deep", label: "深度精读", cnt: deepCnt }] : []),
        ...(starCnt > 0 ? [{ key: "starred", label: "★ 已收藏", cnt: starCnt }] : []),
        ...topicPills,
      ];
      if (!pillDefs.some(p => p.key === activeSearchFilter)) activeSearchFilter = "all";

      document.getElementById("filterPills").innerHTML = pillDefs.map(p => `
        <button class="f-pill ${activeSearchFilter === p.key ? "active" : ""}" data-search-filter="${esc(p.key)}" type="button">
          ${esc(p.label)}<span class="cnt">${p.cnt}</span>
        </button>`).join("");

      let visible = scored.filter(x => {
        if (activeSearchFilter === "benchmark") return isBenchmarkPaper(x.paper);
        if (activeSearchFilter === "deep") return (x.paper.reading_tier || "deep") === "deep";
        if (activeSearchFilter === "starred") return !!starredMap[x.paper.id];
        if (activeSearchFilter.startsWith("topic:")) return x.canonicalTopic === activeSearchFilter.slice(6);
        return true;
      });

      if (sortByHeat) {
        visible.sort((a, b) => {
          const ha = analyzeHeat(a.paper.heat).score ?? -1;
          const hb = analyzeHeat(b.paper.heat).score ?? -1;
          if (hb !== ha) return hb - ha;
          return b.score - a.score;
        });
      } else {
        visible.sort((a, b) => {
          if (b.score !== a.score) return b.score - a.score;
          return String(b.paper.published_on || b.issueDate).localeCompare(String(a.paper.published_on || a.issueDate));
        });
      }

      searchBannerEl.className = "search-banner active";
      searchBannerEl.innerHTML = `
        <div class="search-banner-info">
          全库搜索 <strong>“${esc(searchQuery)}”</strong>：在全部 <strong>${ISSUES.length}</strong> 期（共 ${ALL_PAPERS_LIST.length} 篇去重论文）中命中 <strong>${scored.length}</strong> 篇
        </div>
        <div class="search-banner-actions">
          <button class="scope-btn active" type="button" data-banner-action="scope-all">全库（${ISSUES.length} 期）</button>
          ${issue ? `<button class="scope-btn" type="button" data-banner-action="scope-issue">仅看 ${esc(issue.date)}</button>` : ""}
          <button class="scope-btn" type="button" data-banner-action="clear-search">清空搜索</button>
        </div>`;

      const gridEl = document.getElementById("topicsGrid");
      if (!visible.length) {
        gridEl.innerHTML = `
          <div class="search-results-list">
            <div class="fav-empty-box">
              <h3>全库暂未搜到 “${esc(searchQuery)}”</h3>
              <p>试试更短的关键词（如只输英文词干 <code>frontier</code>、<code>world</code>、<code>osworld</code>、<code>2611</code>，或用空格拆分多个词）。</p>
              <button class="paper-btn" type="button" data-banner-action="clear-search">返回每日书架</button>
            </div>
          </div>`;
      } else {
        gridEl.innerHTML = `
          <div class="search-results-list">
            ${visible.map(item => renderPaperRowHtml(item.paper, {
              secTopic: item.topic,
              issueDate: item.issueDate,
              issueIdx: item.issueIdx,
              isFavView: false,
              isSearchView: true,
              favRec: null,
            })).join("")}
          </div>`;
      }

      document.getElementById("footerStats").textContent =
        `全库搜索显示 ${visible.length} / ${scored.length} 篇命中（全库共 ${ALL_PAPERS_LIST.length} 篇 · ${ISSUES.length} 期）· 点击「收自 YYYY-MM-DD ↗」可直达原期书架`;
    }

    function render() {
      document.body.classList.toggle("compact-mode", !showIntroPreview);
      syncSearchUI();
      updateStarCountsUI();
      tabDailyBtn.classList.toggle("active", activeView === "daily");
      tabFavBtn.classList.toggle("active", activeView === "favorites");

      if (activeView === "favorites") {
        renderFavorites();
        return;
      }

      if (searchQuery && searchScope === "all") {
        renderGlobalSearch();
        return;
      }

      document.getElementById("dailyArchiveRow").style.display = "";
      document.getElementById("favToolbarRow").style.display = "none";
      document.getElementById("shelfSection").style.display = "";
      document.getElementById("heroTitle").textContent = "研究论文书架";
      document.getElementById("heroSub").textContent = "先从书架选方向，再看近期新作、高热老作或获奖与专题补读；顶部搜索框可跨全部历史期号秒搜论文。";
      document.getElementById("sealInner").innerHTML = "<span>論</span><span>文</span><span>書</span><span>架</span>";
      document.getElementById("shelfCaptionTitle").textContent = "主题书架";
      document.getElementById("shelfHint").textContent = "点击书脊直达栏目";

      const issue = ISSUES[currentIdx];
      if (!issue) return;

      const allPapers = [];
      for (const sec of issue.sections) {
        for (const p of sec.papers) allPapers.push({ paper: p, sec });
      }

      document.getElementById("heroEyebrow").textContent = `${issue.sections.length} 个研究方向`;
      document.getElementById("issueCount").textContent = `本期 ${allPapers.length} 篇`;
      prevIssueBtn.disabled = currentIdx >= ISSUES.length - 1;
      nextIssueBtn.disabled = currentIdx <= 0;

      // Render pastel book covers on wooden shelf
      const booksRowEl = document.getElementById("booksRow");
      booksRowEl.style.setProperty("--book-cols", String(issue.sections.length));
      booksRowEl.innerHTML = issue.sections.map((sec, idx) => {
        const meta = TOPIC_META[sec.topic] || { en: sec.topic, zh: sec.topic };
        const isT1 = sec.priority === "tier1";
        return `
          <a class="book-cover c-${idx % 10} ${idx === activeBookIdx ? "is-active" : ""}" href="#topic-${idx}" data-book-idx="${idx}">
            <div class="book-en">${esc(meta.en)}</div>
            <div class="book-zh">${esc(meta.zh)}</div>
            <div class="book-foot">
              <span>${sec.papers.length} 篇</span>
              ${isT1 ? `<span class="book-tier-dot" title="Tier 1 核心主线"></span>` : ""}
            </div>
          </a>`;
      }).join("");

      // Lead Pick card
      const leadObj = allPapers.find(x => x.paper.id === issue.lead.paper_id);
      document.getElementById("leadContainer").innerHTML = `
        <section class="lead-box">
          <div class="lead-label">
            <span>本期首推</span>
            ${issue.lead.section_ref ? `<span class="ref">· ${esc(issue.lead.section_ref)}</span>` : ""}
          </div>
          <h2 class="lead-title">${leadObj ? esc(leadObj.paper.title) : esc(issue.lead.paper_id)}</h2>
          <p class="lead-reason">${esc(issue.lead.reason)}</p>
          <div class="lead-links">
            ${leadObj ? `<a href="#paper-${esc(leadObj.paper.id)}" id="jumpLeadBtn" data-lead-id="${esc(leadObj.paper.id)}">看书架解读</a>` : ""}
            ${leadObj ? `<a href="${esc(leadObj.paper.url)}" target="_blank" rel="noopener">直接读原文</a>` : ""}
          </div>
        </section>`;

      // Filter pills with exact counts
      const freshCnt = allPapers.filter(x => x.paper.lane === "fresh").length;
      const backCnt = allPapers.filter(x => x.paper.lane === "popular_backlist").length;
      const awdCnt = allPapers.filter(x => x.paper.lane === "award" || x.paper.lane === "supplement").length;
      const deepCnt = allPapers.filter(x => (x.paper.reading_tier || "deep") === "deep").length;
      const benchCnt = allPapers.filter(x => isBenchmarkPaper(x.paper)).length;
      const exploreCnt = allPapers.filter(x => isFrontierPaper(x.paper, x.sec.topic)).length;
      const starCnt = allPapers.filter(x => starredMap[x.paper.id]).length;

      const pillDefs = [
        { key: "all", label: "全部", cnt: allPapers.length },
        { key: "fresh", label: "近期新作", cnt: freshCnt },
        { key: "backlist", label: "高热老作", cnt: backCnt },
        ...(awdCnt > 0 ? [{ key: "award_supp", label: "获奖与专题补读", cnt: awdCnt }] : []),
        { key: "deep", label: "深度精读", cnt: deepCnt },
        ...(benchCnt > 0 ? [{ key: "benchmark", label: "Benchmark", cnt: benchCnt }] : []),
        ...(exploreCnt > 0 ? [{ key: "explore", label: "破圈前沿", cnt: exploreCnt }] : []),
        { key: "starred", label: "★ 本期已收藏", cnt: starCnt },
      ];
      document.getElementById("filterPills").innerHTML = pillDefs.map(p => `
        <button class="f-pill ${activeFilter === p.key ? "active" : ""}" data-filter="${p.key}" type="button">
          ${p.label}<span class="cnt">${p.cnt}</span>
        </button>`).join("");

      // Render 2-column magazine grid
      let visibleTotal = 0;
      const gridHtml = issue.sections.map((sec, idx) => {
        const meta = TOPIC_META[sec.topic] || { en: sec.topic, zh: sec.topic };
        let filtered = sec.papers.filter(p => matchesFilter(p, sec.topic));
        if (sortByHeat) {
          filtered = [...filtered].sort((a, b) => {
            const sa = analyzeHeat(a.heat).score ?? -1;
            const sb = analyzeHeat(b.heat).score ?? -1;
            return sb - sa;
          });
        }
        visibleTotal += filtered.length;

        const laneGroups = [
          { key: "fresh", label: "近期新作", cls: "lane-fresh", items: filtered.filter(p => p.lane === "fresh") },
          { key: "popular_backlist", label: "高热老作", cls: "lane-backlist", items: filtered.filter(p => p.lane === "popular_backlist") },
          { key: "award_supp", label: "获奖与专题补读", cls: "lane-award", items: filtered.filter(p => p.lane === "award" || p.lane === "supplement") },
        ].filter(g => g.items.length > 0);

        const groupsHtml = laneGroups.length ? laneGroups.map(g => `
          <div class="lane-group">
            <div class="lane-ribbon ${g.cls}">
              <span>${g.label}</span>
              <span class="l-cnt">${g.items.length} 篇</span>
            </div>
            ${g.items.map(p => renderPaperRowHtml(p, {
              secTopic: sec.topic,
              issueDate: issue.date,
              isFavView: false,
              favRec: null,
            })).join("")}
          </div>`).join("") : `<div class="empty-msg">当前筛选条件下本栏暂无条目。</div>`;

        return `
          <section class="topic-col" id="topic-${idx}">
            <div class="topic-eyebrow">${esc(meta.en)}</div>
            <div class="topic-title-row">
              <h2 class="topic-h2">${esc(meta.zh)}</h2>
              <span class="topic-cnt">${filtered.length} 篇</span>
            </div>
            ${sec.note ? `<p class="topic-note">${esc(sec.note)}</p>` : ""}
            ${groupsHtml}
          </section>`;
      }).join("");

      document.getElementById("topicsGrid").innerHTML = gridHtml;
      if (searchQuery && searchScope === "issue") {
        const globalHits = ALL_PAPERS_LIST.filter(item =>
          scorePaperMatch(item.paper, `${item.topic} ${item.issueDate} ${starredMap[item.paper.id]?.note || ""}`, searchQuery) > 0
        ).length;
        searchBannerEl.className = "search-banner active";
        searchBannerEl.innerHTML = `
          <div class="search-banner-info">
            当前仅在 <strong>${esc(issue.date)}</strong> 本期搜索 <strong>“${esc(searchQuery)}”</strong>，命中 <strong>${visibleTotal}</strong> 篇
          </div>
          <div class="search-banner-actions">
            <button class="scope-btn" type="button" data-banner-action="scope-all">切换全库搜索（全部 ${ISSUES.length} 期命中 ${globalHits} 篇）</button>
            <button class="scope-btn" type="button" data-banner-action="clear-search">清空搜索</button>
          </div>`;
      } else {
        searchBannerEl.className = "search-banner";
        searchBannerEl.innerHTML = "";
      }
      document.getElementById("footerStats").textContent =
        `当前显示 ${visibleTotal} / ${allPapers.length} 篇 · 已收藏 ${Object.keys(starredMap).length} 篇 · 书架共归档 ${ISSUES.length} 期（全库 ${ALL_PAPERS_LIST.length} 篇）`;
    }

    // Populate archive dropdown
    ISSUES.forEach((iss, i) => {
      const opt = document.createElement("option");
      opt.value = i;
      opt.textContent = i === 0 ? `${iss.date}（最新）` : iss.date;
      dateSelect.appendChild(opt);
    });

    // Top view switchers
    document.getElementById("brandHomeBtn").addEventListener("click", (e) => {
      e.preventDefault();
      searchQuery = "";
      activeSearchFilter = "all";
      setView("daily");
    });
    tabDailyBtn.addEventListener("click", () => {
      if (activeView === "daily" && searchQuery) {
        setSearchQuery("");
      } else {
        setView("daily");
      }
    });
    tabFavBtn.addEventListener("click", () => setView("favorites"));
    document.getElementById("backDailyBtn").addEventListener("click", () => setView("daily"));

    document.getElementById("jumpDateBtn").addEventListener("click", () => {
      currentIdx = Number(dateSelect.value);
      render();
    });
    dateSelect.addEventListener("change", () => {
      currentIdx = Number(dateSelect.value);
      render();
    });
    prevIssueBtn.addEventListener("click", () => {
      if (currentIdx < ISSUES.length - 1) {
        currentIdx++;
        dateSelect.value = String(currentIdx);
        render();
      }
    });
    nextIssueBtn.addEventListener("click", () => {
      if (currentIdx > 0) {
        currentIdx--;
        dateSelect.value = String(currentIdx);
        render();
      }
    });

    // Book click handler (supports both daily view jump and favorites view topic filter)
    document.getElementById("booksRow").addEventListener("click", (e) => {
      const favA = e.target.closest("a[data-fav-book-topic]");
      if (favA) {
        e.preventDefault();
        const t = favA.dataset.favBookTopic;
        activeFavTopic = (activeFavTopic === t) ? "all" : t;
        render();
        return;
      }
      const a = e.target.closest("a[data-book-idx]");
      if (!a) return;
      activeBookIdx = Number(a.dataset.bookIdx);
      document.querySelectorAll(".book-cover").forEach((el, i) => el.classList.toggle("is-active", i === activeBookIdx));
    });

    // Lead jump & auto-expand
    document.getElementById("leadContainer").addEventListener("click", (e) => {
      const a = e.target.closest("#jumpLeadBtn");
      if (!a) return;
      const pid = a.dataset.leadId;
      const rowEl = document.getElementById("paper-" + pid);
      const heatEl = document.getElementById("heat-" + pid);
      const readEl = document.getElementById("read-" + pid);
      if (rowEl) rowEl.classList.add("is-reading-open");
      if (heatEl) heatEl.classList.add("open");
      if (readEl) readEl.classList.add("open");
      const hBtn = document.querySelector(`button[data-toggle-heat="${CSS.escape(pid)}"]`);
      if (hBtn) hBtn.classList.add("open");
    });

    // Filter pills (daily view, global search view & favorites view)
    document.getElementById("filterPills").addEventListener("click", (e) => {
      const searchBtn = e.target.closest("button[data-search-filter]");
      if (searchBtn) {
        activeSearchFilter = searchBtn.dataset.searchFilter;
        render();
        return;
      }
      const favBtn = e.target.closest("button[data-fav-filter]");
      if (favBtn) {
        activeFavTopic = favBtn.dataset.favFilter;
        render();
        return;
      }
      const btn = e.target.closest("button[data-filter]");
      if (!btn) return;
      activeFilter = btn.dataset.filter;
      render();
    });

    introToggleBtn.addEventListener("click", () => {
      showIntroPreview = !showIntroPreview;
      introToggleBtn.classList.toggle("active", showIntroPreview);
      introToggleBtn.textContent = showIntroPreview ? "显示导读" : "极简目录";
      document.body.classList.toggle("compact-mode", !showIntroPreview);
    });

    sortHeatBtn.addEventListener("click", () => {
      sortByHeat = !sortByHeat;
      sortHeatBtn.classList.toggle("active", sortByHeat);
      render();
    });

    searchScopeBtn.addEventListener("click", () => {
      searchScope = searchScope === "all" ? "issue" : "all";
      syncSearchUI();
      render();
    });

    globalSearchInput.addEventListener("input", () => {
      setSearchQuery(globalSearchInput.value, { forceAllScope: true, switchToDaily: true });
    });

    globalSearchClearBtn.addEventListener("click", () => {
      setSearchQuery("");
      globalSearchInput.focus();
    });

    searchInput.addEventListener("input", () => {
      setSearchQuery(searchInput.value);
    });

    searchBannerEl.addEventListener("click", (e) => {
      const btn = e.target.closest("button[data-banner-action]");
      if (!btn) return;
      const act = btn.dataset.bannerAction;
      if (act === "clear-search") setSearchQuery("");
      else if (act === "scope-all" || act === "search-all") {
        searchScope = "all";
        activeView = "daily";
        render();
      } else if (act === "scope-issue") {
        searchScope = "issue";
        activeView = "daily";
        render();
      }
    });

    // Keyboard shortcuts: '/' or Cmd/Ctrl+K focuses global search; Esc clears when searching
    document.addEventListener("keydown", (e) => {
      const tag = (e.target && e.target.tagName) ? e.target.tagName.toLowerCase() : "";
      const isEditing = tag === "input" || tag === "textarea" || tag === "select" || (e.target && e.target.isContentEditable);
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        globalSearchInput.focus();
        globalSearchInput.select();
      } else if (e.key === "/" && !isEditing) {
        e.preventDefault();
        globalSearchInput.focus();
        globalSearchInput.select();
      } else if (e.key === "Escape" && (searchQuery || document.activeElement === globalSearchInput || document.activeElement === searchInput)) {
        if (searchQuery) setSearchQuery("");
        if (document.activeElement === globalSearchInput || document.activeElement === searchInput) {
          document.activeElement.blur();
        }
      }
    });

    // Delegated clicks inside grid: empty state jump, issue jump, flame heat toggle, paper title toggle, star toggle
    const topicsGridEl = document.getElementById("topicsGrid");
    topicsGridEl.addEventListener("click", (e) => {
      if (e.target.closest("#emptyGoDailyBtn")) {
        setView("daily");
        return;
      }

      const clearBtn = e.target.closest('button[data-banner-action="clear-search"]');
      if (clearBtn) {
        setSearchQuery("");
        return;
      }

      const jumpBtn = e.target.closest("button[data-jump-issue-idx]");
      if (jumpBtn) {
        const idx = Number(jumpBtn.dataset.jumpIssueIdx);
        const pid = jumpBtn.dataset.jumpPaperId;
        if (!Number.isNaN(idx) && ISSUES[idx]) {
          currentIdx = idx;
          dateSelect.value = String(idx);
          activeView = "daily";
          activeFilter = "all";
          searchQuery = "";
          syncSearchUI();
          render();
          requestAnimationFrame(() => {
            const rowEl = document.getElementById("paper-" + pid);
            const heatEl = document.getElementById("heat-" + pid);
            const readEl = document.getElementById("read-" + pid);
            if (rowEl) {
              rowEl.classList.add("is-reading-open");
              rowEl.scrollIntoView({ behavior: "smooth", block: "center" });
            }
            if (heatEl) heatEl.classList.add("open");
            if (readEl) readEl.classList.add("open");
            const hBtn = document.querySelector(`button[data-toggle-heat="${CSS.escape(pid)}"]`);
            if (hBtn) hBtn.classList.add("open");
          });
        }
        return;
      }

      const heatBtn = e.target.closest("button[data-toggle-heat]");
      if (heatBtn) {
        const pid = heatBtn.dataset.toggleHeat;
        const panel = document.getElementById("heat-" + pid);
        if (panel) {
          const isOpen = panel.classList.toggle("open");
          heatBtn.classList.toggle("open", isOpen);
        }
        return;
      }

      const readBtn = e.target.closest("button[data-toggle-read]");
      if (readBtn) {
        const pid = readBtn.dataset.toggleRead;
        const rowEl = readBtn.closest("article.paper-row");
        const readPanel = document.getElementById("read-" + pid);
        const heatPanel = document.getElementById("heat-" + pid);
        if (readPanel) {
          const opening = readPanel.classList.toggle("open");
          if (rowEl) rowEl.classList.toggle("is-reading-open", opening);
          if (opening && heatPanel) {
            heatPanel.classList.add("open");
            const hBtn = document.querySelector(`button[data-toggle-heat="${CSS.escape(pid)}"]`);
            if (hBtn) hBtn.classList.add("open");
          }
        }
        return;
      }

      const starBtn = e.target.closest("button[data-star-id]");
      if (starBtn) {
        const pid = starBtn.dataset.starId;
        const title = starBtn.dataset.starTitle || PAPER_INDEX[pid]?.paper?.title || pid;
        const rawTopic = starBtn.dataset.starTopic || PAPER_INDEX[pid]?.canonicalTopic || "其他方向";
        const cTopic = canonicalTopic(rawTopic);
        const issueDate = starBtn.dataset.starDate || PAPER_INDEX[pid]?.issueDate || ISSUES[currentIdx]?.date || "";
        const nowStarred = !starredMap[pid];

        if (!nowStarred) {
          delete starredMap[pid];
          removedSeedMap[pid] = true;
          showToast("已移出我的收藏书架");
        } else {
          delete removedSeedMap[pid];
          const pObj = PAPER_INDEX[pid]?.paper;
          starredMap[pid] = {
            date: issueDate,
            paper_id: pid,
            title,
            topic: cTopic,
            custom_topic: cTopic,
            url: pObj?.url || "",
            intro: pObj?.intro || "",
            starred_at: todayISO(),
            verdict: "liked",
            note: "",
          };
          const zhTopic = TOPIC_META[cTopic]?.zh || cTopic;
          showToast(`已收藏至「${zhTopic}」· 点右上角「★ 我的收藏」随时查看`);
        }
        saveStars();

        if (activeView === "favorites" || activeFilter === "starred") {
          render();
        } else {
          // Sync both quick star button & expanded inline star button without collapsing open reading panel
          document.querySelectorAll(`button[data-star-id="${CSS.escape(pid)}"]`).forEach(btn => {
            btn.classList.toggle("starred", nowStarred);
            if (btn.classList.contains("star-quick-btn")) {
              btn.textContent = nowStarred ? "★" : "☆";
              btn.title = nowStarred ? "已收藏（点击取消）" : "收藏到我的书架";
            } else {
              btn.textContent = nowStarred ? "★ 已收藏" : "☆ 收藏";
            }
          });
          updateStarCountsUI();
        }
      }
    });

    // Change custom topic folder or edit note inside Favorites view
    topicsGridEl.addEventListener("change", (e) => {
      const sel = e.target.closest("select[data-fav-topic-id]");
      if (sel) {
        const pid = sel.dataset.favTopicId;
        if (starredMap[pid]) {
          starredMap[pid].custom_topic = sel.value;
          saveStars();
          showToast(`已归类至「${TOPIC_META[sel.value]?.zh || sel.value}」`);
          render();
        }
      }
    });
    topicsGridEl.addEventListener("input", (e) => {
      const inp = e.target.closest("input[data-fav-note-id]");
      if (inp) {
        const pid = inp.dataset.favNoteId;
        if (starredMap[pid]) {
          starredMap[pid].note = inp.value;
          saveStars();
        }
      }
    });

    // Backup & Restore JSON for Favorites
    document.getElementById("downloadFavJsonBtn").addEventListener("click", () => {
      const vals = Object.values(starredMap);
      if (!vals.length) {
        showToast("当前没有可导出的收藏");
        return;
      }
      const blob = new Blob([JSON.stringify(vals, null, 2)], { type: "application/json;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `daily-paper-bookmarks-${todayISO()}.json`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      showToast(`已导出 ${vals.length} 篇收藏备份`);
    });

    const importFileInput = document.getElementById("importFavFileInput");
    document.getElementById("importFavJsonBtn").addEventListener("click", () => importFileInput.click());
    importFileInput.addEventListener("change", async () => {
      const file = importFileInput.files && importFileInput.files[0];
      if (!file) return;
      try {
        const text = await file.text();
        const parsed = JSON.parse(text);
        const list = Array.isArray(parsed) ? parsed : Object.values(parsed || {});
        let imported = 0;
        for (const item of list) {
          if (!item || !item.paper_id) continue;
          const pid = item.paper_id;
          const idx = PAPER_INDEX[pid];
          const cTopic = canonicalTopic(item.custom_topic || item.topic || idx?.canonicalTopic || "其他方向");
          starredMap[pid] = {
            date: item.date || idx?.issueDate || "",
            paper_id: pid,
            title: item.title || idx?.paper?.title || pid,
            topic: cTopic,
            custom_topic: cTopic,
            url: item.url || idx?.paper?.url || "",
            intro: item.intro || idx?.paper?.intro || "",
            starred_at: item.starred_at || item.date || todayISO(),
            verdict: item.verdict || "liked",
            note: item.note || "",
          };
          delete removedSeedMap[pid];
          imported++;
        }
        saveStars();
        render();
        showToast(`已恢复 ${imported} 篇收藏`);
      } catch {
        showToast("导入失败：请确认是合法的 JSON 备份文件");
      } finally {
        importFileInput.value = "";
      }
    });

    document.getElementById("exportStarBtn").addEventListener("click", async () => {
      const vals = Object.values(starredMap);
      if (!vals.length) {
        showToast("还没有收藏的论文");
        return;
      }
      const jsonl = vals.map(v => JSON.stringify({
        date: v.date || todayISO(),
        paper_id: v.paper_id,
        title: v.title,
        topic: v.custom_topic || v.topic || "",
        verdict: v.verdict || "liked",
        note: v.note || "",
      })).join("\n");
      try {
        await navigator.clipboard.writeText(jsonl);
        showToast(`已复制 ${vals.length} 条记录，可直接粘贴到 profile/feedback.jsonl`);
      } catch {
        prompt("请复制以下 JSONL 到 profile/feedback.jsonl：", jsonl);
      }
    });

    function applyTheme(mode) {
      document.documentElement.setAttribute("data-theme", mode);
      themeBtn.textContent = mode === "dark" ? "浅色" : "深色";
      try { localStorage.setItem(STORAGE_KEY_THEME, mode); } catch {}
    }
    try {
      if (localStorage.getItem(STORAGE_KEY_THEME) === "dark") applyTheme("dark");
    } catch {}
    themeBtn.addEventListener("click", () => {
      const cur = document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
      applyTheme(cur === "dark" ? "light" : "dark");
    });

    render();
  </script>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Render Daily Paper issues to HTML or legacy JSON.")
    parser.add_argument("--issues-dir", type=Path, help="Directory of archived issues/*.json")
    parser.add_argument("--issue", type=Path, help="Single issue JSON file to render")
    parser.add_argument("--export-legacy", type=Path, help="Export a single issue JSON into legacy bookshelf format")
    parser.add_argument("--output", type=Path, help="Output file path (HTML or legacy JSON)")
    args = parser.parse_args()

    if args.export_legacy:
        issue = json.loads(args.export_legacy.read_text(encoding="utf-8"))
        legacy = to_legacy_issue(issue)
        rendered = json.dumps(legacy, ensure_ascii=False, indent=2)
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(rendered, encoding="utf-8")
            print(f"Exported legacy JSON to {args.output}")
        else:
            print(rendered)
        return 0

    issues: list[dict[str, Any]] = []
    if args.issue:
        issues.append(json.loads(args.issue.read_text(encoding="utf-8")))
    else:
        idir = args.issues_dir or (REPO_ROOT / "issues")
        for p in sorted(idir.glob("*.json"), reverse=True):
            issues.append(json.loads(p.read_text(encoding="utf-8")))

    if not issues:
        print("Error: no issue JSON files found to render. Pass --issue or populate issues/.", file=sys.stderr)
        return 1

    issues.sort(key=lambda x: str(x.get("date", "")), reverse=True)
    # Optional repo-synced seed bookmarks (profile/bookmarks.json)
    bookmarks_path = REPO_ROOT / "profile" / "bookmarks.json"
    seed_bookmarks: list[dict[str, Any]] = []
    if bookmarks_path.exists():
        try:
            loaded_bm = json.loads(bookmarks_path.read_text(encoding="utf-8"))
            if isinstance(loaded_bm, list):
                seed_bookmarks = loaded_bm
        except Exception:
            seed_bookmarks = []
    # Escape closing script tags safely for inline JSON embedding
    embedded_json = json.dumps(issues, ensure_ascii=False).replace("</", "<\\/")
    embedded_bm = json.dumps(seed_bookmarks, ensure_ascii=False).replace("</", "<\\/")
    html = HTML_TEMPLATE.replace("__ISSUES_JSON__", embedded_json).replace("__BOOKMARKS_JSON__", embedded_bm)

    out = args.output or (REPO_ROOT / "dist" / "index.html")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(f"Rendered {len(issues)} issue(s) to {out} ({len(html)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
