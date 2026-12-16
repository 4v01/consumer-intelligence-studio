#!/bin/bash
set -eu
cd "$(dirname "$0")/engine"
if [ ! -x .venv/bin/python ]; then
    echo "请先安装 Python 3.10 或以上版本，再按 docs/HOME.md 创建虚拟环境。"
    exit 1
fi
exec .venv/bin/python examples/workspace.py --open
