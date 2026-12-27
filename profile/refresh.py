"""Run python3 profile/refresh.py locally. Anonymous GitHub Search snapshot."""
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen


def search(kind, query, page=1):
    url = f"https://api.github.com/search/{kind}?q=author:m17kea+{query}&per_page=100&page={page}"
    with urlopen(url, timeout=25) as response:
        data = json.load(response)
    if data["incomplete_results"]:
        raise ValueError("Incomplete GitHub search")
    return data


def commits():
    first = search("commits", "is:public")
    total = first["total_count"]
    if not 0 < total <= 1000:
        raise ValueError("Check search coverage before updating")
    rows = first["items"][:]
    for page in range(2, (total + 99) // 100 + 1):
        batch = search("commits", "is:public", page)
        if batch["total_count"] != total:
            raise ValueError("Results changed during pagination")
        rows.extend(batch["items"])
    if len({(r["repository"]["id"], r["sha"]) for r in rows}) != total:
        raise ValueError("Missing or overlapping search pages")
    if any(r["repository"]["private"] for r in rows):
        raise ValueError("Expected only public results")
    return len({r["sha"] for r in rows if (r["author"] or {}).get("login") == "m17kea"})


def draw(count, merged, issues, date):
    values = (count, merged, issues)
    title = f"{count} distinct commits, {merged} merged pull requests, {issues} issues opened"
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="900" height="220" viewBox="0 0 900 220" role="img">
<title>{title}</title>
<style>
.bg{{fill:#f7f7f5}}.bar{{fill:#e1e2df}}.blue{{fill:#075fce}}text{{fill:#171719;font-family:Arial,sans-serif}}
@media(prefers-color-scheme:dark){{.bg{{fill:#0b1016}}.bar{{fill:#36414b}}.blue{{fill:#87e6ff}}text{{fill:#f2f6fa}}}}
</style>
<rect width="900" height="220" class="bg"/>
"""
    for i, (n, label) in enumerate(zip(values, ("Commits", "Merged PRs", "Issues opened"))):
        x = 27 + i * 300
        style = ('fill="#ff591e"', 'class="blue"', 'class="blue"')[i]
        svg += f"""<g transform="translate({x} 0)">
<text y="100" font-size="94" letter-spacing="-5" font-weight="bold">{n}</text>
<text y="149" font-size="32" letter-spacing="-1">{label}</text>
<rect y="177" width="246" height="13" class="bar"/>
<rect y="177" width="{246 * n / max(values):.2f}" height="13" {style}/>
</g>
"""
    block = (f"![{title}](./profile/activity.svg)\n\n"
             f"*GitHub public search · {date} UTC · One count per authored commit SHA on indexed default branches.*")
    return svg + "</svg>\n", block


def refresh():
    count = commits()
    merged = search("issues", "is:public+is:pr+is:merged")["total_count"]
    issues = search("issues", "is:public+is:issue")["total_count"]
    if min(count, merged, issues) <= 0:
        raise ValueError("Unexpected empty result")
    date = datetime.now(timezone.utc).strftime("%d %b %Y")
    svg, block = draw(count, merged, issues, date)
    readme = Path(__file__).resolve().parents[1] / "README.md"
    updated, n = re.subn(r"<!-- activity -->.*?<!-- /activity -->",
                         f"<!-- activity -->\n{block}\n<!-- /activity -->",
                         readme.read_text(), flags=re.S)
    if n != 1:
        raise ValueError("Expected one activity block")
    print(block)
    Path(__file__).with_name("activity.svg").write_text(svg)
    readme.write_text(updated)


if __name__ == "__main__":
    refresh()
