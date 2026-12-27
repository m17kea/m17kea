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


def refresh():
    count = commits()
    merged = search("issues", "is:public+is:pr+is:merged")["total_count"]
    issues = search("issues", "is:public+is:issue")["total_count"]
    if min(count, merged, issues) <= 0:
        raise ValueError("Unexpected empty result")
    date = datetime.now(timezone.utc).strftime("%d %b %Y")
    block = (f"**{count}** distinct commits · **{merged}** merged pull requests · **{issues}** issues opened\n\n"
             f"*GitHub public search · {date} UTC · One count per authored commit SHA on indexed default branches.*")
    readme = Path(__file__).resolve().parents[1] / "README.md"
    updated, n = re.subn(r"<!-- activity -->.*?<!-- /activity -->",
                         f"<!-- activity -->\n{block}\n<!-- /activity -->",
                         readme.read_text(), flags=re.S)
    if n != 1:
        raise ValueError("Expected one activity block")
    print(block)
    readme.write_text(updated)


if __name__ == "__main__":
    refresh()
