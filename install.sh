#!/bin/bash
# ============================================================
# 图书馆座位智能识别系统 — 首次安装脚本
# ============================================================
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$SCRIPT_DIR/venv"

echo "=================================================="
echo "  📚 首次安装"
echo "=================================================="

# 检查 python3
if ! command -v python3 &>/dev/null; then
    echo "❌ 未找到 python3"
    echo "   请执行: sudo apt install python3 python3-venv python3-full"
    exit 1
fi
echo "✅ Python: $(python3 --version)"

# 检查 venv 模块
if ! python3 -c "import venv" &>/dev/null; then
    echo "📦 安装 python3-venv..."
    sudo apt-get install -y python3-venv python3-full
fi

# 创建虚拟环境
if [ ! -f "$VENV_DIR/bin/activate" ]; then
    echo "🔧 创建虚拟环境..."
    python3 -m venv "$VENV_DIR"
fi

source "$VENV_DIR/bin/activate"

echo "📦 安装 Python 依赖..."
pip install --upgrade pip -q
pip install \
    "fastapi==0.111.0" \
    "uvicorn==0.30.1" \
    "sqlalchemy==2.0.30" \
    "python-jose[cryptography]==3.3.0" \
    "passlib[bcrypt]==1.7.4" \
    "bcrypt==4.0.1" \
    "python-multipart==0.0.9" \
    "apscheduler==3.10.4" \
    "websockets==12.0"

echo ""
echo "✅ 安装完成！"
echo ""
echo "   启动服务请执行: ./start.sh"
echo ""
