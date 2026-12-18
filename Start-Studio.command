#!/bin/bash
set -eu
cd "$(dirname "$0")/engine"
export PATH="/Library/Frameworks/Python.framework/Versions/3.12/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
fail() {
  echo "安装未完成。请检查网络和 Python 3.12 安装，然后重新双击启动。"
  exit 1
}
if [ ! -x .venv/bin/python ]; then
    if ! python3 -c 'import sys;sys.exit(sys.version_info<(3,10))' 2>/dev/null; then
        echo "请从 python.org 安装 Python 3.12 后重新双击启动。"
        open "https://www.python.org/downloads/macos/" || true
        exit 1
    fi
    python3 -m venv .venv || fail
fi
if ! .venv/bin/python -c 'import consumer_intelligence, playwright.sync_api, pptx, sklearn, openpyxl, xlsxwriter, jieba' >/dev/null 2>&1; then
    echo "正在准备本地工作台和登录窗口，首次安装需要联网…"
    .venv/bin/python -m pip install --quiet -e '.[report,browser]' || fail
    # Optional prebuilt matcher. Never require a Rust compiler on the user's Mac.
    if .venv/bin/python -c 'import sys;sys.exit(sys.version_info<(3,11))'; then
        .venv/bin/python -m pip install --quiet --only-binary=:all: --retries 0 --timeout 8 'ahocorasick-rs==1.0.4' 2>/dev/null ||
            echo "本机使用 Python 完成来源初筛。"
    fi
fi
if [ ! -d "/Applications/Google Chrome.app" ] && ! .venv/bin/python -c 'from playwright.sync_api import sync_playwright;import pathlib;pw=sync_playwright().start();ok=pathlib.Path(pw.chromium.executable_path).exists();pw.stop();raise SystemExit(not ok)' >/dev/null 2>&1; then
    echo "正在下载专用浏览器…"
    .venv/bin/python -m playwright install chromium || fail
fi
echo "Studio 运行期间请保留此窗口。"
exec .venv/bin/python examples/workspace.py --open
