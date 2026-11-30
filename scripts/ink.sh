#!/usr/bin/env bash
# Decrypt the hidden-cat source, rebuild it into the site, and re-encrypt.
# Usage: scripts/ink.sh /path/to/ink-key.txt
set -euo pipefail
key="${1:?usage: scripts/ink.sh /path/to/ink-key.txt}"
root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root"
age -d -i "$key" scripts/ink.age | tar -xz
( cd .ink && npm install --silent )
node .ink/build.mjs
tar -cz -C . --exclude node_modules --exclude out .ink | age -e -i "$key" > scripts/ink.age
echo "rebuilt: assets/art/footer-fjord.svg + assets/js/ink.js; scripts/ink.age refreshed"
