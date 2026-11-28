#!/usr/bin/env bash
# Enregistre des fichiers dans le dépôt depuis GitHub Actions, avec nouvel essai si un passage a poussé entre-temps.
# Usage : bash .github/enregistrer.sh "Message" fichier [fichier…]
set -u
message="$1"; shift
git config user.name "passage-automatique"
git config user.email "actions@users.noreply.github.com"
git add "$@"
git diff --cached --quiet && exit 0
git commit -m "$message du $(date -u +'%Y-%m-%d') UTC"
for essai in 1 2 3 4 5; do
  if git pull --rebase -X theirs && git push; then exit 0; fi
  git rebase --abort 2>/dev/null || true
  sleep $((essai * 15))
done
exit 1
