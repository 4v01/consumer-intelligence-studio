# TU Stage 4 / Engine 0.3.3

## Scope
This release adds retrieval and execution infrastructure. TI and the Stage 3 annotation results are unchanged. The 200 new candidate pairs are pending review, not newly confirmed events.

## Run offline
```bash
python -m pip install -e '.[local,test]'
python examples/build_tu_stage4.py --source '../AC Quiz(1).xlsx'
python -m pytest tests -q
```
Requires local Stage 3 `outputs_tu3/events.json` (private). Defaults: seed 42, k=10, 96-dimensional character-token FastText skip-gram with subwords, window 5, 25 epochs, one worker; TF-IDF character 2–4 grams; SVD up to 128 dimensions. Corpus-trained unsupervised embeddings are not pretrained semantic encoders. The FastText model is private and is saved in outputs_tu4. RRF ranks unordered candidate pairs by best directional rank per backend, sum across backends, constant 60. Top 200 previously unreviewed pairs are queued, without automatic event linkage.

## Pretrained adapter (not executed in current environment)
Install `.[embedding]`, then run with `--model Qwen/Qwen3-Embedding-0.6B --revision <exact model repository commit>` (or `BAAI/bge-m3`). Weights must already be cached or explicitly enable `--allow-download`. No remote code trusted. Uses normalized symmetric document embeddings, no task-specific query prefix. Validate retrieval quality before use. Sources: https://github.com/QwenLM/Qwen3-Embedding ; https://github.com/FlagOpen/FlagEmbedding ; https://github.com/UKPLab/sentence-transformers . These are candidates, not measured winners. Local weights not redistributed.

## Model execution
`examples/run_model_tasks.py` accepts JSONL tasks, a versioned prompt JSON, explicit model and revision, SQLite cache, and output JSONL path. It requires `--authorize-external-transfer` for external API calls. Install `.[api]` and set OPENAI_API_KEY locally. Do not commit credentials. The model identifier should itself be a pinned snapshot if supported; the revision string is caller metadata, not an independently verified provider revision. Runner validates results with PromptSpec, retries failures, writes validated envelopes, and reuses cache by task, prompt, provider/model/revision and parameters. Output appends on rerun; deduplicate by input/prompt/model identity before import. The live API has not been exercised. Synthetic provider tests are not inference results. No final model result is imported automatically into TU.

## Skill
`skills/consumer-intelligence/SKILL.md` is portable workflow guidance, not an installed tool. Copy into a compatible agent skill directory and make the engine and local assets accessible. The JSON prompts remain canonical. See references/task-map.md. This improves workflow replay, not guaranteed deterministic model inference.

## Results and next experiment
See outputs_tu4/retrieval_report.json and test_report.txt. All three retrieval methods recover 26/26 known same-event pairs at symmetric top-10, on the same corpus. These pairs were selected by earlier lexical retrieval; there is no independent gold evaluation or estimate of all-event recall. The 42 reviewed pairs are not enough for robust supervised fine-tuning. Use event-family grouped holdout, independently sample new positive/negative pairs from multiple retrieval methods, measure recall@k and precision on reviewed samples, then train a small pair scorer or contrastive adapter if enough independent groups exist. Keep uncertainty and unlabeled pairs separate. Expand ABSA with the runner after permission or via dialogue review. No new ABSA labels or event clusters claimed for this release.
