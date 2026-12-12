#!/usr/bin/env bash
set -euo pipefail
script="$(pwd)/scripts/scheduled-publication.py"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
# Confirm the actual site inventory works with its mounts, modules and theme.
HUGO_BASEURL=https://zzamboni.org/ hugo list published --environment production > "$work/site.csv"
grep -q 'publishDate' "$work/site.csv"
cd "$work"
mkdir -p content/post
cat > hugo.toml <<'EOF'
baseURL = "https://zzamboni.org/"
timeZone = "Europe/Zurich"
EOF
cat > sitemap.xml <<'EOF'
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>https://zzamboni.org/</loc></url>
  <url><loc>https://zzamboni.org/post/live/</loc></url>
</urlset>
EOF
post() {
  printf '+++\ntitle = "%s"\ndate = "%s"\ndraft = %s\n+++\nFixture\n' "$1" "$2" "$3" > "content/post/$1.md"
}
post due 2026-12-11T09:00:00 false
post live 2026-12-11T09:00:00 false
post draft 2026-12-11T09:00:00 true
post future 2026-12-12T09:00:00 false
post old 2026-12-09T09:00:00 false
python3 "$script" --since 2026-12-10T08:00:00Z --clock 2026-12-11T07:55:00Z --sitemap sitemap.xml | tee before.txt
grep -Fx 'Due and missing: 0' before.txt
python3 "$script" --since 2026-12-10T08:00:00Z --clock 2026-12-11T08:01:00Z --sitemap sitemap.xml | tee after.txt
grep -Fx 'Due and missing: 1' after.txt
grep -Fx '/post/due' after.txt
# Apply must be refused even with simulated inputs and main enabled.
if GITHUB_REF=refs/heads/main SCHEDULED_PUBLICATION_ENABLED=true python3 "$script" --apply --since 2026-12-10T08:00:00Z --sitemap sitemap.xml; then
  echo 'Unexpectedly accepted simulated apply' >&2
  exit 1
fi
