#!/bin/bash
set -eu
cd "$(dirname "$0")/engine"
export PATH="/Library/Frameworks/Python.framework/Versions/3.12/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
if [ ! -x .venv/bin/python ]; then
  if ! python3 -c 'import sys;sys.exit(sys.version_info<(3,10))' 2>/dev/null; then
    echo "请先从 python.org 安装 Python 3.12，再双击启动。"
    open "https://www.python.org/downloads/macos/"
    exit 1
  fi
  python3 -m venv .venv
fi
if ! .venv/bin/python -c 'from consumer_intelligence.app import workspace; import pptx' >/dev/null 2>&1; then
  echo "首次运行需要联网准备基础分析与报告组件。安装进度如下，失败时请检查网络与 Python 版本。"
  .venv/bin/python -m pip install -e '.[report]'
fi
echo "请保留此窗口。按 Control+C 停止工作台。"
exec .venv/bin/python -m consumer_intelligence.app.workspace --open
