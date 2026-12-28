# 参与维护

请先阅读[安全说明](SECURITY.md)。复现问题优先使用 [samples](samples/) 内的合成样本。提交说明请写清数据口径、验证命令及可见变化。新图表请同时覆盖缺失值、零值、样本不足和导出底表。新增依赖请记录上游地址、版本与许可。

开发任务的范围、分级验收和交接见 [Studio 开发工作流](docs/DEVELOPMENT_WORKFLOW.md)。Codex 等仓库 Agent 从 [AGENTS.md](AGENTS.md) 进入。

在仓库根目录检查暂存区，再进入 engine 运行测试。

```bash
python3 engine/examples/check_public.py
cd engine
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[test,report,browser]'
python -m pytest -q tests
```

安装系统 Chromium 后可运行 `python examples/check_tracker.py` 与 `python examples/check_pulse.py`。两项均使用临时数据目录。历史案例回归测试保留在 legacy/ti-tu，缺少私有输入时会跳过。请勿为运行它们而上传真实案例。

公开可读不等同于授予开源许可。仓库尚未对原创部分指定统一开源许可证。第三方组件按各自许可使用，详见[致谢](ACKNOWLEDGMENTS.md)。
