#!/usr/bin/env bash
# Publication sur Cloudflare Pages : page chiffrée + service d'enregistrement des équipes (functions/ et KV).
# Variables : PAGE_MOT_DE_PASSE, CLOUDFLARE_API_TOKEN, CLOUDFLARE_ACCOUNT_ID, PROJET.
# Si le jeton n'a pas le droit « Workers KV Storage », la page est publiée sans le service : rien ne casse.
set -euo pipefail
WR="npx --yes wrangler@4"

python chiffrer.py site publie
test ! -e publie/donnees.json

$WR pages project create "$PROJET" --production-branch main >/dev/null 2>&1 || true

# Espace de stockage des équipes : retrouvé par son nom, créé s'il n'existe pas
trouver_id() {
  $WR kv namespace list 2>/dev/null | python -c "import json, sys
t = sys.stdin.read()
try:
    l = json.loads(t[t.find('['):]) if '[' in t else []
except ValueError:
    l = []
print(next((n['id'] for n in l if n.get('title') == 'set-nba-equipes'), ''))" || true
}
ID=$(trouver_id)
if [ -z "$ID" ]; then
  $WR kv namespace create set-nba-equipes >/dev/null 2>&1 || true
  ID=$(trouver_id)
fi

{
  echo "name = \"$PROJET\""
  echo 'pages_build_output_dir = "publie"'
  echo 'compatibility_date = "2026-11-01"'
  if [ -n "$ID" ]; then
    echo '[[kv_namespaces]]'
    echo 'binding = "EQUIPES"'
    echo "id = \"$ID\""
  fi
} > wrangler.toml

if [ -n "$ID" ]; then
  # Le service ne connaît que l'empreinte du jeton tiré du mot de passe
  python equipes.py --empreinte | $WR pages secret put ECRITURE_EMPREINTE --project-name "$PROJET" >/dev/null
  echo "Service des équipes : stockage $ID, prêt."
  if [ -n "${GITHUB_JETON_PAGE:-}" ]; then
    printf '%s' "$GITHUB_JETON_PAGE" | $WR pages secret put GITHUB_JETON --project-name "$PROJET" >/dev/null
    echo "Recalcul après enregistrement : activé."
  fi
else
  echo "::warning::Stockage KV indisponible (droit « Workers KV Storage : Edit » manquant sur le jeton ?) : page publiée sans la saisie des équipes."
fi

$WR pages deploy --branch main --commit-dirty=true
