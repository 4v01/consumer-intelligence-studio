# 快速开始 · Release 1.3

解压整个目录后，直接打开 **engine/outputs_tu13/TU_Dashboard.html**。使用「人工复核」保存并应用情感修订，然后在「探索与导出」核对渠道差异，或点击「组装 Deck」生成报告。操作说明见 `USER_GUIDE.md` 第 I 节。

要用自己的新 Excel/CSV 做原始 TI 分析，请用下方 Quick Delivery 命令。随包的完整 TU 快照、训练划分和模型对照使用本案例的 1,000 帖。


1. Read `USER_GUIDE.md` for Winnie’s day-to-day workflow.
2. Read `README.md` for the full technical structure, installation, commands and model limitations.
3. Open a terminal in `engine/` and install:

   ```bash
   python -m pip install -e ".[test,report,browser]"
   ```

4. To use the fast TI route without any model:

   ```bash
   python examples/build_quick_delivery.py "../AC Quiz(1).xlsx" --out outputs_tu13/Quick_Delivery.html --deck outputs_tu13/Quick_Delivery.pptx
   ```

5. To build the full TU dashboard and native-chart deck:

   ```bash
   python examples/build_release.py
   python examples/serve_release.py --port 8765
   ```

   Open `http://127.0.0.1:8765`.

6. Run tests:

   ```bash
   python -m pytest -q tests
   python examples/check_release.py
   python examples/check_sentiment_basis.py
   python examples/check_native_export.py
   ```

The source workbook is private project data. Do not upload it, post-level exports, credentials or model caches to a public repository.
