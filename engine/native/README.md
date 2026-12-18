# Studio Similarity

跨账号文案和素材比对的可选 Rust 加速模块。Python 负责 Unicode 规范化、过滤无账号记录和报告输出，Rust 在释放 GIL 后生成候选并计算四字符集合的 Jaccard 相似度。相同素材独立命中。每组最多取 80 条，候选上限 8 万对。截断时按素材、完全相同的文本、短语的顺序处理，同类按首次出现排序。

安装需要 Rust 工具链与 Python 3.10 以上。在 engine 目录、工作台虚拟环境中运行以下命令，安装后重启工作台。

```sh
python -m pip install ./native
cargo test --locked --manifest-path native/Cargo.toml
python -m pytest -q tests/test_similarity.py tests/test_research.py
```

未安装或无法加载扩展时使用 Python。更新 Rust 源文件后需重新安装本地扩展。现有的 ahocorasick-rs 是独立的来源短语筛选依赖。
