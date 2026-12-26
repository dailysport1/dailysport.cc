#!/bin/bash
# deploy.sh — публикация файлов в GitHub-репозиторий через Contents API.
#
# Использование:
#   bash scripts/deploy.sh site/            — залить всю папку site/ (рекурсивно, с сохранением структуры)
#   bash scripts/deploy.sh site/index.html  — залить один файл (в корень репозитория)
#
# Пути в репозитории считаются относительно переданной папки:
#   site/blog/post.html  ->  blog/post.html

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=/dev/null
source "$SCRIPT_DIR/config.sh"

if [ -z "${GITHUB_TOKEN:-}" ] || [ -z "${GITHUB_OWNER:-}" ] || [ -z "${GITHUB_REPO:-}" ]; then
  echo "ОШИБКА: заполните scripts/config.sh (GITHUB_TOKEN, GITHUB_OWNER, GITHUB_REPO)"
  exit 1
fi

API="https://api.github.com/repos/$GITHUB_OWNER/$GITHUB_REPO/contents"
AUTH="Authorization: Bearer $GITHUB_TOKEN"
ACCEPT="Accept: application/vnd.github+json"

upload_file() {
  local file_path="$1" remote_path="$2"

  case "$(basename "$file_path")" in
    config.sh|.DS_Store|*.pem|*.key)
      echo "  ПРОПУСК (не публикуется): $remote_path"; return 0 ;;
  esac

  local sha="" check payload response http_code body
  FILE_B64=$(base64 -i "$file_path" | tr -d '\n')
  export FILE_B64

  check=$(curl -s -o /tmp/gh_check.json -w "%{http_code}" -H "$AUTH" -H "$ACCEPT" "$API/$remote_path?ref=$GITHUB_BRANCH")
  if [ "$check" = "200" ]; then
    sha=$(python3 -c "import json;print(json.load(open('/tmp/gh_check.json')).get('sha',''))" 2>/dev/null || echo "")
  fi

  if [ -n "$sha" ] && [ "$sha" = "$(git hash-object --no-filters "$file_path")" ]; then
    unset FILE_B64; echo "  без изменений: $remote_path"; return 0
  fi

  payload=$(python3 - "$remote_path" "$sha" "$GITHUB_BRANCH" <<'PY'
import json, os, sys
path, sha, branch = sys.argv[1:4]
data = {"message": ("Update " if sha else "Add ") + path,
        "content": os.environ["FILE_B64"], "branch": branch}
if sha:
    data["sha"] = sha
print(json.dumps(data))
PY
  )

  response=$(curl -s -w "\n%{http_code}" -X PUT -H "$AUTH" -H "$ACCEPT" -d "$payload" "$API/$remote_path")
  http_code=$(echo "$response" | tail -1)
  body=$(echo "$response" | sed '$d')
  unset FILE_B64

  if [ "$http_code" = "200" ] || [ "$http_code" = "201" ]; then
    echo "  OK: $remote_path"
  else
    echo "  ОШИБКА: $remote_path — HTTP $http_code"
    echo "$body" | head -5
    return 1
  fi
}

if [ $# -eq 0 ]; then
  echo "Использование: bash scripts/deploy.sh site/  |  bash scripts/deploy.sh site/index.html"
  exit 1
fi

echo "Репозиторий: $GITHUB_OWNER/$GITHUB_REPO ($GITHUB_BRANCH) -> ${SITE_URL:-}"
echo ""

success=0; fail=0
for arg in "$@"; do
  if [ -d "$arg" ]; then
    base="${arg%/}"
    while IFS= read -r f; do
      if upload_file "$f" "${f#"$base"/}"; then success=$((success+1)); else fail=$((fail+1)); fi
    done < <(find "$base" -type f ! -name '.DS_Store')
  elif [ -f "$arg" ]; then
    if [ "$(basename "$arg")" = "index.html" ] && [ "$arg" != "site/index.html" ]; then
      echo "ОТКАЗ: $arg — одиночный index.html попадёт в корень репозитория и перезапишет главную. Используйте: bash scripts/deploy.sh site/"; fail=$((fail+1)); continue
    fi
    if upload_file "$arg" "$(basename "$arg")"; then success=$((success+1)); else fail=$((fail+1)); fi
  else
    echo "ПРОПУСК: $arg — не файл и не папка"
  fi
done

echo ""
echo "Готово. Успешно: $success, ошибок: $fail"
[ "$fail" -eq 0 ] && echo "GitHub Pages обновится через 1-2 минуты: ${SITE_URL:-}"

if [ "$fail" -eq 0 ] && [ -d "${1:-}" ]; then
  echo ""
  python3 "$SCRIPT_DIR/indexnow.py" || echo "IndexNow не отправлен — повторите: python3 scripts/indexnow.py"
fi
