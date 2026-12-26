# PositionAnalyzer

Standalone Stockfish analysis and draft ChessBud puzzle-conversion POC. The runner uses a local Stockfish UCI executable; `python-chess` validates FENs, converts PV moves to SAN, and replays lines. It does not provide evaluations.

## Run it

On macOS with Homebrew:

```sh
brew install stockfish
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python analyze.py
python convert.py
```

If Stockfish is not on `PATH`, pass its executable path or set `STOCKFISH`:

```sh
STOCKFISH=/path/to/stockfish python analyze.py
python analyze.py --engine /path/to/stockfish
```

The sample set is static in [`data/positions.json`](data/positions.json). It contains three Lichess puzzle records and no downloader. Lichess stores the FEN before a setup move in each puzzle record; the file preserves that source FEN and move separately from `display_fen`, which is the position sent to Stockfish and shown to a learner.

The analysis command writes [`results/stockfish_experiments.json`](results/stockfish_experiments.json). The converter consumes that file and writes [`results/puzzle_candidates.json`](results/puzzle_candidates.json). The findings and limitations are in [`reports/analysis.md`](reports/analysis.md).

## Scope

This POC ends at local UCI analysis, replay-derived evidence, and draft tap-based candidate JSON. It has no Android UI or app integration, database, production import pipeline, or general chess-concept classifier.
