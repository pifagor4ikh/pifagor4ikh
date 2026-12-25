import hashlib
import html
import json
import os
import subprocess
from collections import Counter
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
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
    '<picture><source media="(prefers-color-scheme: light)" srcset="assets/header-light.gif">'
    '<img width="100%" src="assets/header-dark.gif" alt="mankeyl"></picture>'
]
rows = []
graphics = set()


def graphic(svg):
    path = assets / ("chart-" + hashlib.sha256(svg.encode()).hexdigest()[:16] + ".svg")
    path.write_text(svg, encoding="utf-8")
    graphics.add(path)
    return f'<img width="100%" src="{path.as_posix()}" alt="">'


def row(label, cells, span=1):
    head = f'<td width="174" valign="top" rowspan="{span}"><strong>{label}</strong></td>' if label else ""
    rows.append(f"<tr>{head}{cells}</tr>")


row("About", '<td colspan="2">I build Windows apps for gaming and coding.<br>I also contribute to open-source networking software.</td>')
for i,r in enumerate(repos):
    label = {0:"Featured",2:"Also shipping"}.get(i,"")
    span = min(2,len(repos)) if i==0 else len(repos)-2 if i==2 else 1
    url = esc(r["html_url"])
    branch = quote(r["default_branch"], safe="")
    history = f"{url}/commits/{branch}/?author={USER}"
    stars = f'<a href="{url}/stargazers">{count(r["stargazers_count"],"star")}</a>'
    forks = f'<a href="{url}/forks">{count(r["forks_count"],"fork")}</a>'
    row(label, f'<td width="490"><strong><a href="{url}">{esc(r["title"])}</a></strong><br>'
        f'{esc(r["summary"])}</td><td width="180" align="right">{esc(r["tech"])}<br>'
        f'<a href="{history}">{count(r["count"],"commit")}</a><br>'
        f'<sub>{stars} · {forks}</sub></td>', span)

latest = sorted(releases, reverse=True)[:5]
for i,(date,title,tag,pre,url) in enumerate(latest):
    day = datetime.fromisoformat(date[:10]).strftime("%d %b %Y")
    status = " · pre-release" if pre else ""
    release_list = url.split("/releases/", 1)[0] + "/releases"
    row("Latest releases" if not i else "",
        f'<td><a href="{esc(release_list)}">{esc(title)}</a> &nbsp; <a href="{esc(url)}">{esc(tag)}</a>{status}</td>'
        f'<td align="right">{day}</td>',len(latest))


if languages:
    items = []
    for lang,n in languages.most_common():
        pct = n*100/sum(languages.values())
        value = f"{pct:.1f}%" if pct >= .05 else "&lt;0.1%"
        bar = graphic('<svg xmlns="http://www.w3.org/2000/svg" width="300" height="6" viewBox="0 0 300 6">'
                      '<rect width="300" height="6" fill="#848d97" opacity=".28"/>'
                      f'<rect width="{max(1,round(pct*3,2))}" height="6" fill="#ff6c24"/></svg>')
        items.append(f'{bar}<br>{esc(lang)} &nbsp; <strong>{value}</strong>')
    columns = ["<br>".join(items[i::2]) for i in range(2)]
    row("Languages", f'<td colspan="2"><table><tr><td width="310" valign="top">{columns[0]}</td>'
        f'<td width="310" valign="top">{columns[1]}</td></tr></table>'
        f'<sub>Share of code by bytes in my own public repositories ({own}).</sub></td>')

if commits:
    dates = [datetime.fromisoformat(t.replace("Z","+00:00")) for t in commits.values()]
    days = Counter(t.date() for t in dates)
    hours = Counter(t.hour for t in dates)
    weekend = sum(t.weekday() > 4 for t in dates)/len(dates)
    peak,high = hours.most_common(1)[0]
    day,n = days.most_common(1)[0]
    bars = []
    for i in range(24):
        h = max(2,round(56*hours[i]/high))
        color = "#ff6c24" if hours[i] else "#808080"
        bars.append(f'<rect x="{i*32}" y="{56-h}" width="27" height="{h}" fill="{color}"/>')
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 763 56" width="763" height="56">' + "".join(bars) + "</svg>"
    chart = graphic(svg)
    row("Activity", f'<td colspan="2"><strong>{len(dates):,}</strong> commits &nbsp; · &nbsp; '
        f'<strong>{len(days)}</strong> active days &nbsp; · &nbsp; <strong>{weekend:.0%}</strong> on weekends<br><br>'
        f'Commits by hour · UTC &nbsp; · &nbsp; Peak <strong>{peak:02}:00</strong> ({high} commits)<br>{chart}'
        f'<br>Busiest day — {day:%d %b %Y} ({count(n,"commit")}).<br>'
        f'<sub>@{USER} · Default branches of the {len(repos)} projects above</sub></td>')


blocks.append("<table>\n"+"\n".join(rows)+"\n</table>")
blocks.append('<p align="center"><a href="https://t.me/mankeyl">Telegram @mankeyl</a> &nbsp; · &nbsp; Discord <strong>mankeyl</strong></p>')
if commits:
    lines = [f"{i:02}:00   {hours[i]}" for i in range(24)]
    blocks.append("<details>\n<summary>Hourly counts (UTC)</summary>\n<pre>" +
                  "\n".join("      ".join(lines[i::8]) for i in range(8)) + "</pre>\n</details>")
for old in assets.glob("chart-*.svg"):
    if old not in graphics:
        old.unlink()
Path("README.md").write_text("\n\n".join(blocks)+"\n",encoding="utf-8",newline="\n")
print(len(repos),"projects,",len(commits),"commits,",len(latest),"recent releases")
