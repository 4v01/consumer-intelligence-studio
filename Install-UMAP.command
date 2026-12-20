#!/bin/bash
set -eu
cd "$(dirname "$0")/engine"
if [ ! -x .venv/bin/python ]; then
  echo "请先双击 Start-Studio.command 初始化工作台，再回来安装 UMAP。"
  exit 1
fi
echo "正在为本机工作台安装 UMAP 投影组件，首次运行需要联网。"
.venv/bin/python -m pip install -e '.[projection]'
.venv/bin/python -c 'import umap'
echo "安装完成，请重启工作台，在研究图谱勾选 UMAP 投影。"
