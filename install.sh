#!/bin/bash
# skill-manager 一键安装脚本
# 用法: bash <(curl -fsSL https://raw.githubusercontent.com/YOUR_REPO/main/install.sh)
# 或本地: bash scripts/install.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "🔧 skill-manager 安装"
echo
echo "运行 Python 安装脚本..."
python3 "$SCRIPT_DIR/scripts/install.py"
