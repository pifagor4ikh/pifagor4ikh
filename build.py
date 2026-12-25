import hashlib
import html
import json
import os
import subprocess
from collections import Counter
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

USER = "pifagor4ikh"
EXTRA = ["endercodezz/BYDLO"]
PINNED = []  # Optional full names, in order, e.g. ["pifagor4ikh/CLAUDE-BRAINROT"]
COPY = {
    "pifagor4ikh/tarkov-flea-market-reselling": ("Tarkov Flea Market", "Compare crafting and resale profits in Escape from Tarkov.", "Node.js"),
    "pifagor4ikh/CLAUDE-BRAINROT": ("CLAUDE-BRAINROT", "Loop videos next to Claude Code or Codex on Windows.", "Electron"),
    "endercodezz/BYDLO": ("BYDLO", "I contribute to this multi-protocol VPN client.", "Rust"),
}
token = os.getenv("GH_TOKEN") or subprocess.check_output(["gh","auth","token"],text=True).strip()


def api(path):
    req = Request("https://api.github.com/" + path, headers={
        "User-Agent": "mankeyl-profile", "Authorization": "Bearer " + token,
        "Accept": "application/vnd.github+json"})
    with urlopen(req, timeout=40) as r:
        return json.load(r)


def pages(path):
    sep = "&" if "?" in path else "?"
    page = 1
    while True:
        batch = api(f"{path}{sep}per_page=100&page={page}")
        yield from batch
        if len(batch) < 100:
            return
        page += 1


def eligible(r):
    return (r["visibility"] == "public" and not r["private"] and not r["fork"]
            and not r["archived"] and not r["disabled"] and r["name"].lower() != USER)


repos = [r for r in pages(f"users/{USER}/repos?type=public") if eligible(r)
         and r["owner"]["login"] == USER]
for name in EXTRA:
    try:
        extra = api("repos/" + name)
    except HTTPError as e:
        if e.code != 404:
            raise
    else:
        if eligible(extra) and extra["full_name"] == name:
            repos.append(extra)

commits, releases, languages = {}, [], Counter()
own = 0
for r in repos:
    name = r["full_name"]
    base = "repos/" + name
    r["title"], r["summary"], r["tech"] = COPY.get(name, (
        r["name"], r["description"] or "View the project on GitHub.", r["language"] or "GitHub"))
    if r["owner"]["login"] == USER:
        languages.update(api(base + "/languages"))
        own += 1
    try:
        authored = {c["sha"]: c["commit"]["author"]["date"]
                    for c in pages(base + "/commits?author=" + USER)}
    except HTTPError as e:
        if e.code != 409:
            raise
        authored = {}
    commits.update(authored)
    r["count"] = len(authored)
    for rel in pages(base + "/releases"):
        if not rel["draft"] and rel["published_at"]:
            releases.append((rel["published_at"], r["title"], rel["tag_name"],
                             rel["prerelease"], rel["html_url"]))


def rank(r):
    name = r["full_name"]
    return (len(PINNED)-PINNED.index(name) if name in PINNED else 0,
            r["stargazers_count"], r["pushed_at"] or "", r["count"], name)


repos.sort(key=rank, reverse=True)
assets = Path("assets")
assets.mkdir(exist_ok=True)


def esc(value):
    return html.escape(str(value), quote=True)


def count(n, word):
    return f"{n:,} {word}" + ("" if n == 1 else "s")


blocks = [
    '<img align="right" width="104" height="104" src="assets/orb.gif" alt="">',
    '# mankeyl',
    'I build Windows apps for gaming and coding. I also contribute to open-source networking software.',
    '<br clear="right">',
]
for i,r in enumerate(repos):
    if i == 0:
        blocks.append("## Featured")
    if i == 2:
        blocks.append("## Also shipping")
    stats = " · ".join([esc(r["tech"]), count(r["count"], "commit") + " by me",
                        count(r["stargazers_count"], "star"), count(r["forks_count"], "fork")])
    blocks.append(f'<p><strong>{esc(r["title"])}</strong> · <a href="{esc(r["html_url"])}">Repository ↗</a><br>\n'
                  f'{esc(r["summary"])}<br>\n<sub>{stats}</sub></p>')

latest = sorted(releases, reverse=True)[:5]
if latest:
    blocks.append("## Latest releases")
    rows = []
    for date,title,tag,pre,url in latest:
        day = datetime.fromisoformat(date[:10]).strftime("%d %b %Y")
        status = " · pre-release" if pre else ""
        rows.append(f'<li>{day} · <strong>{esc(title)}</strong> · {esc(tag)}{status} · '
                    f'<a href="{esc(url)}">Release notes ↗</a></li>')
    blocks.append("<ul>\n" + "\n".join(rows) + "\n</ul>")

if languages:
    blocks.append("## Languages")
    values = []
    for lang,n in languages.most_common():
        pct = n*100/sum(languages.values())
        value = f"{pct:.1f}%" if pct >= .05 else "&lt;0.1%"
        values.append(f"<strong>{esc(lang)}</strong> {value}")
    blocks.append("<p>" + " · ".join(values) + "</p>")
    blocks.append(f"<sub>Share of code by bytes in my own public repositories ({own}).</sub>")

if commits:
    dates = [datetime.fromisoformat(t.replace("Z","+00:00")) for t in commits.values()]
    days = Counter(t.date() for t in dates)
    hours = Counter(t.hour for t in dates)
    weekend = sum(t.weekday() > 4 for t in dates)/len(dates)
    peak,high = hours.most_common(1)[0]
    day,n = days.most_common(1)[0]
    blocks.extend(["## Activity", f"**{len(dates):,}** commits · **{len(days)}** active days · **{weekend:.0%}** of commits on weekends"])
    bars = []
    for i in range(24):
        h = max(2,round(56*hours[i]/high))
        color = "#ff6c24" if hours[i] else "#808080"
        bars.append(f'<rect x="{i*32}" y="{56-h}" width="27" height="{h}" fill="{color}"/>')
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 763 56" width="763" height="56">' + "".join(bars) + "</svg>"
    path = assets / ("hours-" + hashlib.sha256(svg.encode()).hexdigest()[:16] + ".svg")
    path.write_text(svg,encoding="utf-8")
    for old in assets.glob("hours-*.svg"):
        if old != path:
            old.unlink()
    blocks.append(f'<p>Commits by hour from 00:00 to 23:00 UTC · Peak <strong>{peak:02}:00</strong> ({high} commits)<br>\n'
                  f'<img width="100%" src="{path.as_posix()}" alt="Hourly distribution"></p>')
    blocks.append(f"Busiest day — **{day:%d %b %Y}** ({count(n,'commit')}).")
    rows = [f"{i:02}:00   {hours[i]}" for i in range(24)]
    blocks.append("<details>\n<summary>Hourly counts (UTC)</summary>\n<pre>" +
                  "\n".join("      ".join(rows[i::8]) for i in range(8)) + "</pre>\n</details>")
    blocks.append(f"<sub>@{USER} · Default branches of the {len(repos)} projects above</sub>")

blocks.extend(["---", '<p><a href="https://t.me/mankeyl">Telegram @mankeyl</a> · Discord <strong>mankeyl</strong></p>'])
Path("README.md").write_text("\n\n".join(blocks)+"\n",encoding="utf-8",newline="\n")
print(len(repos),"projects,",len(commits),"commits,",len(latest),"recent releases")
