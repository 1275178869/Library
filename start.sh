#!/bin/bash
# ============================================================
# 图书馆座位智能识别系统 — 启动脚本
# 首次使用前请先手动执行 install.sh
# ============================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$SCRIPT_DIR/venv"

# 检查 venv 是否存在
if [ ! -f "$VENV_DIR/bin/activate" ]; then
    echo "❌ 虚拟环境不存在，请先执行安装脚本:"
    echo ""
    echo "   bash install.sh"
    echo ""
    exit 1
fi

source "$VENV_DIR/bin/activate"

IP=$(hostname -I 2>/dev/null | awk '{print $1}')
echo "=================================================="
echo "  📚 图书馆座位智能识别系统"
echo "=================================================="
echo ""
echo "   本机:  http://localhost:8000/"
[ -n "$IP" ] && echo "   外网:  http://${IP}:8000/"
echo "   管理:  http://localhost:8000/admin"
echo "   文档:  http://localhost:8000/docs"
echo ""
echo "   Ctrl+C 停止"
echo "=================================================="

cd "$SCRIPT_DIR/backend"
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
