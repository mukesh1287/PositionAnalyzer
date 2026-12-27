# Repository guidance

## Scope and user preferences

- Work only in this repository. Do not inspect or modify the separate ChessBud Android repository.
- This repository is a standalone chess-analysis and puzzle-conversion proof of concept, not a production app.
- The user prefers to proceed step by step and review concrete results before implementation decisions are expanded.
- Do not commit or push unless the user explicitly asks. The current POC is intentionally being held for later review.
- Do not download or process the full Lichess puzzle database. Keep any sample set small and static.

## Existing POC

- `analyze.py` uses a local Stockfish UCI executable for engine analysis.
- `convert.py` consumes recorded engine output and drafts narrow observation-puzzle candidates.
- `data/positions.json` is the frozen sample input; `results/` contains recorded output. `README.md` is the single project summary and experiment record.
- `python-chess` may parse boards and replay lines, but Stockfish is the source of engine evaluations and principal variations.
- Preserve source metadata, raw engine data, replay-derived facts, and ChessBud interpretation as distinct data.
- Do not present a Stockfish score/PV or source theme as a pedagogical concept without explaining the interpretation.

## LLM concept-matching exploration (paused)

- The user manually tried local Qwen3 30B A3B with an outpost concept prompt based on ideas from Jeremy Silman's *How to Reassess Your Chess*, using one middlegame FEN. See `README.md` for the exact position and observed results.
- First, Qwen misread the FEN and proposed c5; it later corrected the pawn-chase point after being challenged.
- With a board representation and no supplied target square, it proposed d6 but did not establish which side's knight could use it, practical reachability, or useful influence. This was an uncertain result.
- These informal prompts are evidence that board parsing by the LLM is a problem and that a board diagram alone has not shown strategic matching to be reliable. They are not a benchmark and do not establish a general conclusion about Qwen.
- No model training, fine-tuning, LLM integration, or large-scale game filtering has been implemented. Qwen was only a local trial model; the book-based concept guide was intended as prompt context, not model training.
- The user has paused this exploration. Do not start implementing an LLM pipeline unless asked.

## If the user resumes the LLM experiment

1. Let `python-chess` or another chess library provide verified board facts and legal-move facts; do not rely on the model to parse FEN.
2. Ask the model to find candidate instances from a concept guide without pre-supplying the target square or answer.
3. Check every proposed fact and candidate with code and relevant Stockfish lines. Treat model output as a proposal, not truth.
4. Measure precision and omissions on a small human-reviewed set spanning multiple middlegame concepts before considering scale or fine-tuning.
5. Keep any drafted child-facing observation prompt separate from raw model, source, and engine evidence; request educator review for pedagogical usefulness.
