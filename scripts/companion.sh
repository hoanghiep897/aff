#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

if ! command -v python3 >/dev/null || ! command -v node >/dev/null || ! command -v npm >/dev/null; then
  echo "Cần Python 3.10+ và Node.js 22.22.2+/24.15.0+ (đúng phiên bản tương thích Catbus)."
  exit 1
fi
node -e 'const [m,n,p]=process.versions.node.split(".").map(Number);if(!(m>=26||m===24&&(n>15||n===15&&p>=0)||m===22&&(n>22||n===22&&p>=2))){console.error("Catbus yêu cầu Node 22.22.2+, 24.15.0+ hoặc 26+.");process.exit(1)}'
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
fi
if ! .venv/bin/python -c 'import fastapi, uvicorn' >/dev/null 2>&1; then
  .venv/bin/python -m pip install -r requirements.txt
fi
if [ ! -x .tools/node_modules/.bin/catbus ]; then
  npm install --no-audit --no-fund --prefix .tools catbus-cli@0.3.0
fi
if [ "${1:-start}" = login ]; then
  case "${2:-}" in
    douyin|xhs|kuaishou|bilibili)
      exec .tools/node_modules/.bin/catbus "$2" auth login
      ;;
    tiktok)
      echo "TikTok yêu cầu phiên cookie hợp lệ của chính bạn trong Catbus; xem tài liệu Catbus."
      echo "Không nhập hoặc gửi cookie vào website AFF."; exit 1
      ;;
    *) echo "Dùng: bash scripts/companion.sh login douyin|xhs|kuaishou|bilibili"; exit 1 ;;
  esac
elif [ "${1:-start}" = start ]; then
  exec .venv/bin/python -m companion
elif [ "${1:-start}" = local ]; then
  echo "Mở http://127.0.0.1:8000 để sử dụng toàn bộ app trực tiếp trên máy."
  exec .venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8000
else
  echo "Dùng: bash scripts/companion.sh [start|login <nguồn>|local]"; exit 1
fi
