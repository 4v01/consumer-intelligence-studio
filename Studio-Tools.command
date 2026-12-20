#!/bin/bash
set -eu
cd "$(dirname "$0")/engine"
if [ ! -x .venv/bin/python ]; then
  echo "请先运行 Start-Studio.command。"
  exit 1
fi
echo "按需选择本机组件。1 登录采集   2 UMAP 投影   3 Rust 匹配加速   4 句向量"
read -r -p "输入编号并回车，其他输入取消 " tool
case "$tool" in
  1) .venv/bin/python -m pip install -e '.[browser]'
     if [ ! -d "/Applications/Google Chrome.app" ]; then
       .venv/bin/python -m playwright install chromium
     fi ;;
  2) .venv/bin/python -m pip install -e '.[projection]' ;;
  3) .venv/bin/python -m pip install --only-binary=:all: ahocorasick-rs==1.0.4 ;;
  4) .venv/bin/python -m pip install -e '.[embedding]' ;;
  *) exit 0 ;;
esac
echo "请关闭后重新启动工作台。"
