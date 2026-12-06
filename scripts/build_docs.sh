#!/usr/bin/env bash
# Build the docs site with Zensical: English into site/, then French into
# site/fr. The order matters, since the English build empties site/.
#
# zensical.toml and zensical.fr.toml configure the two builds. Both run
# strict, so a broken link or anchor fails the build. Then it checks what
# the two separate builds could get wrong:
#
# - GitHub Pages serves the root 404.html for every missing URL, in either
#   language, so it must be the English one.
# - A page's language selector points at the same page in each language
#   (overrides/partials/alternate.html).
# - Both languages have the stylesheet, which overrides/ provides.
#
# CI, scripts/ci_local.sh and `make docs` run it:
#
#   bash scripts/build_docs.sh
set -euo pipefail

cd "$(dirname "$0")/.."

zensical build --strict --clean -f zensical.toml
zensical build --strict -f zensical.fr.toml

fail() {
  echo "::error::$1" >&2
  exit 1
}

grep -q '<html lang="en"' site/404.html ||
  fail "site/404.html is not the English 404 page"

page=getting-started/installation/
for file in "site/${page}index.html" "site/fr/${page}index.html"; do
  for target in "/ddigraph/$page\" hreflang=\"en\"" "/ddigraph/fr/$page\" hreflang=\"fr\""; do
    grep -q "href=\"$target class=\"md-select__link\"" "$file" ||
      fail "$file's language selector does not link to $target"
  done
done

for dir in site site/fr; do
  [ -f "$dir/stylesheets/extra.css" ] || fail "$dir/stylesheets/extra.css is missing"
done
