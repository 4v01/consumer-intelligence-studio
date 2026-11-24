# Start Here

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
