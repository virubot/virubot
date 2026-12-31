#!/usr/bin/env python3
"""Generate a profile dashboard SVG using GitHub's public REST API."""

import os
import json
import html
import urllib.request
import urllib.error
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "virubot")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = Path("assets/github-dashboard.svg")
API = "https://api.github.com"

def api_get(url):
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "virubot-profile-readme-updater",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))

def esc(value):
    return html.escape(str(value or ""), quote=True)

def shorten(value, limit=43):
    value = str(value or "No repository description")
    return value if len(value) <= limit else value[:limit - 1] + "…"

def text(x, y, value, size=15, fill="#c9d1d9", weight="normal", family="monospace"):
    return (
        f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" '
        f'font-weight="{weight}" font-family="{family}">{esc(value)}</text>'
    )

def rect(x, y, w, h, fill="#0d1117", stroke="#30363d", radius=12):
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" '
        f'fill="{fill}" stroke="{stroke}"/>'
    )

def main():
    user = api_get(f"{API}/users/{USERNAME}")
    repos = []
    page = 1
    while page <= 10:
        batch = api_get(
            f"{API}/users/{USERNAME}/repos?per_page=100&page={page}&sort=updated&type=owner"
        )
        if not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1

    own_repos = [r for r in repos if not r.get("fork") and not r.get("archived")]
    stars = sum(r.get("stargazers_count", 0) for r in own_repos)
    forks = sum(r.get("forks_count", 0) for r in own_repos)

    language_bytes = Counter()
    for repo in own_repos:
        if not repo.get("language"):
            continue
        try:
            langs = api_get(repo["languages_url"])
            language_bytes.update(langs)
        except (urllib.error.URLError, TimeoutError, ValueError):
            language_bytes[repo["language"]] += 1

    total_bytes = sum(language_bytes.values()) or 1
    top_languages = language_bytes.most_common(5)
    projects = sorted(
        own_repos,
        key=lambda r: r.get("pushed_at") or "",
        reverse=True
    )[:4]

    W, H = 1120, 610
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="100%" viewBox="0 0 {W} {H}" role="img">',
        '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#101d29"/><stop offset="1" stop-color="#0b1118"/>'
        '</linearGradient></defs>',
        f'<rect width="{W}" height="{H}" rx="18" fill="url(#g)" stroke="#30363d"/>',
        text(32, 42, "> GITHUB STATS", 22, "#39d353", "bold"),
    ]

    # Four metric tiles.
    metrics = [
        ("PUBLIC REPOS", len(own_repos)),
        ("TOTAL STARS", stars),
        ("FORKS", forks),
        ("FOLLOWERS", user.get("followers", 0)),
    ]
    tile_y, tile_w, tile_h, gap = 65, 250, 95, 24
    for i, (label, value) in enumerate(metrics):
        x = 32 + i * (tile_w + gap)
        parts += [
            rect(x, tile_y, tile_w, tile_h, "#111923", "#263442", 10),
            text(x + 18, tile_y + 30, label, 12, "#8b949e", "bold"),
            text(x + 18, tile_y + 72, f"{value:,}", 31, "#39d353", "bold"),
        ]

    # Language panel.
    parts += [
        rect(32, 185, 500, 185, "#0d151e", "#263442", 10),
        text(52, 216, "> LANGUAGES", 17, "#39d353", "bold"),
    ]
    palette = ["#58a6ff", "#f1e05a", "#b392f0", "#f0883e", "#3fb950"]
    for i, (lang, count) in enumerate(top_languages):
        y = 250 + i * 23
        pct = count / total_bytes * 100
        parts += [
            text(52, y, lang, 13),
            f'<rect x="180" y="{y-12}" width="{220*pct/100:.1f}" height="10" rx="4" fill="{palette[i]}"/>',
            text(425, y, f"{pct:.1f}%", 12, "#c9d1d9"),
        ]
    if not top_languages:
        parts.append(text(52, 255, "No language data available yet.", 13))

    # Recent repositories / project cards.
    parts += [
        rect(552, 185, 536, 185, "#0d151e", "#263442", 10),
        text(572, 216, "> RECENT PROJECTS", 17, "#39d353", "bold"),
    ]
    for i, repo in enumerate(projects):
        col, row = i % 2, i // 2
        x, y = 572 + col * 250, 247 + row * 57
        name = shorten(repo.get("name"), 25)
        desc = shorten(repo.get("description"), 30)
        parts += [
            text(x, y, name, 13, "#f0f6fc", "bold"),
            text(x, y + 18, desc, 10, "#8b949e"),
            text(x, y + 36, f"★ {repo.get('stargazers_count', 0)}  ·  {repo.get('language') or 'Other'}", 10, "#58a6ff"),
        ]
    if not projects:
        parts.append(text(572, 250, "No public repositories found.", 13))

    # Footer / account metadata.
    updated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    parts += [
        rect(32, 390, 1056, 180, "#0d151e", "#263442", 10),
        text(52, 423, "> PROFILE", 17, "#39d353", "bold"),
        text(52, 455, f"@{USERNAME}", 21, "#f0f6fc", "bold"),
        text(52, 482, f"Name: {user.get('name') or USERNAME}", 13),
        text(52, 506, f"Public gists: {user.get('public_gists', 0)}", 13),
        text(52, 530, f"Account created: {(user.get('created_at') or '')[:10]}", 13),
        text(650, 530, f"Updated: {updated}", 11, "#8b949e"),
        text(650, 555, "Source: GitHub REST API · Public repositories", 10, "#8b949e"),
        "</svg>",
    ]

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(parts), encoding="utf-8")
    print(f"Generated {OUT} for @{USERNAME} using {len(own_repos)} public non-fork repositories.")

if __name__ == "__main__":
    main()
