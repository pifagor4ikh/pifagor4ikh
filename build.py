import hashlib
import html
import json
import os
import subprocess
import textwrap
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
files = {}
orange, white, grey = "#ff6c24", "#f5f5f5", "#c5c5c5"
plain = []
esc = lambda s: html.escape(str(s), quote=True)


def picture(dark, light, alt):
    return ('<picture><source media="(prefers-color-scheme: light)" '
            f'srcset="{light}"><img width="100%" src="{dark}" alt="{esc(alt)}"></picture>')


blocks = [picture("assets/header-dark.gif", "assets/header-light.gif", "mankeyl")]


def line(x,y,value,size=17,color=white,bold=False,end=False):
    weight = 700 if bold else 400
    anchor = "end" if end else "start"
    return (f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
            f'font-weight="{weight}" fill="{color}">{esc(value)}</text>')


def rect(x,y,w,h,fill):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}"/>'


def add(label, height, body, alt, url=None, last=True):
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="864" '
           f'height="{height}" viewBox="0 0 864 {height}" font-family="Arial, Liberation Sans, sans-serif">'
           + rect(0,0,864,height,"black") + line(32,31,label,17,grey)
           + body + (rect(32,height-1,800,1,"#666") if last else rect(224,height-1,608,1,"#383838")) + "</svg>")
    paths = []
    for palette in [
        {"black":"#0d1117",white:"#f0f6fc",grey:"#c9d1d9","#666":"#484f58","#383838":"#30363d","#333":"#30363d","#444":"#484f58"},
        {"black":"#ffffff",white:"#1f2328",grey:"#424a53",orange:"#b63b00","#666":"#afb8c1","#383838":"#d1d9e0","#333":"#d1d9e0","#444":"#afb8c1"},
    ]:
        themed = svg
        for color, replacement in palette.items():
            themed = themed.replace(f'fill="{color}"', f'fill="{replacement}"')
        path = assets / (hashlib.sha256(themed.encode()).hexdigest()[:16] + ".svg")
        files[path] = themed
        paths.append(path.as_posix())
    image = picture(*paths, alt)
    blocks.append(f'<a href="{esc(url)}">{image}</a>' if url else image)
    if label:
        plain.append(f"<h3>{esc(label)}</h3>")
    text = esc(alt)
    plain.append(f'<p><a href="{esc(url)}">{text}</a></p>' if url else f"<p>{text}</p>")


bio = ["I build Windows apps for gaming and coding.", "I also contribute to open-source networking software."]
add("About",76,line(224,31,bio[0])+line(224,55,bio[1])," ".join(bio))
for i,r in enumerate(repos):
    title,tech = r["title"],r["tech"]
    info = f'{r["count"]} commits'
    counts = f'{r["stargazers_count"]} stars / {r["forks_count"]} forks'
    desc = textwrap.wrap(r["summary"],width=49,max_lines=3,placeholder="…") or [""]
    body = line(224,31,textwrap.shorten(title,36,placeholder="…") if " " in title else title[:34],20,white,True)
    body += line(832,31,tech[:18],15,grey,end=True)+line(832,55,info,15,orange,end=True)
    body += line(832,77,counts,14,grey,end=True)
    for j,s in enumerate(desc):
        body += line(224,55+22*j,s,16,grey)
    add({0:"Featured",2:"Also shipping"}.get(i,""),98+22*max(0,len(desc)-2),body,
        f'{title} — {r["summary"]} {tech} · {r["count"]} of my commits · {counts}',
        r["html_url"], i in (1,len(repos)-1))

latest = sorted(releases,reverse=True)[:5]
for i,(date,title,tag,pre,url) in enumerate(latest):
    version = tag[:19] + (" · pre-release" if pre else "")
    day = datetime.fromisoformat(date[:10]).strftime("%d %b %Y")
    body = line(224,31,title[:25])+line(496,31,version,14,orange)+line(832,31,day,15,grey,end=True)
    add("Latest releases" if not i else "",50,body,f"{title} · {version} · {day}",url,i==len(latest)-1)

if languages:
    items = languages.most_common()
    if len(items)>10:
        items = items[:9]+[("Other",sum(n for _,n in items[9:]))]
    body, values = "", []
    for i,(lang,n) in enumerate(items):
        pct = n*100/sum(languages.values())
        x,y = 224+320*(i%2),31+40*(i//2)
        value = f"{pct:.1f}%" if pct>=.05 else "<0.1%"
        body += line(x,y,lang,16)+line(x+288,y,value,15,orange,end=True)
        body += rect(x,y+7,288,3,"#333")+rect(x,y+7,round(2.88*pct,2),3,orange)
        values.append(f"{lang} {value}")
    note = f"Share of code by bytes in my own public repositories ({own})."
    h = 40*((len(items)+1)//2)+56
    add("Languages",h,body+line(224,h-20,note,14,grey),note+" "+", ".join(values))

if commits:
    dates = [datetime.fromisoformat(t.replace("Z","+00:00")) for t in commits.values()]
    days = Counter(t.date() for t in dates)
    hours = Counter(t.hour for t in dates)
    stats = [(len(dates),"My commits"),(len(days),"Active days"),
             (f"{sum(t.weekday()>4 for t in dates)/len(dates):.0%}","On weekends")]
    body = ""
    for i,(v,k) in enumerate(stats):
        x=224+204*i
        body += line(x,44,v,32,white,True)+line(x,68,k,15,grey)
    peak,high = hours.most_common(1)[0]
    day,n = days.most_common(1)[0]
    body += line(224,102,"Commits by hour · UTC",15,grey)+line(832,102,f"Peak {peak:02}:00",15,grey,end=True)
    for i in range(24):
        h = max(2,round(64*hours[i]/high))
        body += rect(224+i*25,178-h,21,h,orange if hours[i] else "#444")
    for i in range(0,25,6):
        body += line(224+i*25-(10 if i==24 else 0),198,f"{i:02}",13,grey)
    best = f"Busiest day: {day:%d %b %Y} ({n} commits)."
    note = f"@{USER} · Default branches of the {len(repos)} projects above"
    body += line(224,229,best,16)+line(224,254,note,14,grey)
    add("Activity",274,body,", ".join(f"{v} {k}" for v,k in stats)+f". Peak {peak:02}:00 UTC. "+best+" "+note)

contacts = '<p align="center"><a href="https://t.me/mankeyl">Telegram @mankeyl</a> &nbsp; · &nbsp; Discord <b>mankeyl</b></p>'
readme = "<p>\n"+"<br>\n".join(blocks)+"\n</p>\n\n"+contacts+"\n\n<details>\n<summary>Text version</summary>\n"+"\n".join(plain)+"\n</details>\n"
for path,svg in files.items():
    path.write_text(svg,encoding="utf-8",newline="\n")
for path in assets.glob("*.svg"):
    if path not in files and len(path.stem)==16 and all(c in "0123456789abcdef" for c in path.stem):
        path.unlink()
Path("README.md").write_text(readme,encoding="utf-8",newline="\n")
print(len(repos),"projects,",len(commits),"commits,",len(latest),"recent releases")
