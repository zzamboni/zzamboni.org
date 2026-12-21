"""Generate the public queue before rendering, so a post coming due cannot be missed."""
import csv
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit


def queue(inventory, now):
    rows = csv.DictReader(io.StringIO(inventory))
    fields = {"kind", "section", "draft", "publishDate", "title", "permalink"}
    if not fields.issubset(rows.fieldnames or []):
        raise ValueError("Unexpected Hugo inventory columns")
    posts = []
    for row in rows:
        if (row["kind"], row["section"], row["draft"].lower()) != ("page", "post", "false"):
            continue
        date = datetime.fromisoformat(row["publishDate"].replace("Z", "+00:00"))
        if date > now:
            posts.append({
                "title": row["title"],
                "publishDate": date.astimezone(timezone.utc).isoformat(),
                "permalink": urlsplit(row["permalink"]).path,
            })
    return {"generated": now.isoformat(), "posts": sorted(posts, key=lambda p: p["publishDate"])}


if __name__ == "__main__":
    now = datetime.now(timezone.utc)
    inventory = subprocess.run(
        ["hugo", "list", "future", "--environment", "production", "--clock", now.isoformat()],
        env={**os.environ, "HUGO_BASEURL": sys.argv[1]},
        check=True, stdout=subprocess.PIPE, text=True, timeout=180,
    ).stdout
    feed = queue(inventory, now)
    target = Path("public/scheduled.json")
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(feed, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Scheduled posts: {len(feed['posts'])}")
