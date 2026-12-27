# PositionAnalyzer POC

This repository records an exploratory chess-analysis and puzzle-conversion proof of concept. The goal was to find positions from puzzles and games that could become observation puzzles: a learner studies a position, notices something meaningful, and responds by tapping a square. A useful result needs both sound chess evidence and an explanation of what the learner is meant to notice.

The work is on hold. The Stockfish experiment showed that engine lines do not provide the teaching explanation we wanted. A small manual Qwen trial explored whether a model could propose book-based concepts, but it did not establish that this approach was reliable. There is no LLM pipeline, broad game filtering, Android integration, or production import process in this repository.

## Scope and files

The implemented CLI experiment uses a small, frozen set of three Lichess puzzle records. It does not access Lichess at runtime and does not download or process the full puzzle database. Lichess puzzle records store a FEN before a setup move; the input preserves that source FEN and move separately from the displayed position sent to Stockfish.

- [`data/positions.json`](data/positions.json) contains the frozen sample and source metadata.
- [`analyze.py`](analyze.py) runs local Stockfish analysis and records raw engine output.
- [`convert.py`](convert.py) replays engine lines and drafts narrow observation-puzzle candidates.
- [`results/stockfish_experiments.json`](results/stockfish_experiments.json) contains recorded analyses.
- [`results/puzzle_candidates.json`](results/puzzle_candidates.json) contains converter output.

`python-chess` validates FENs, controls the UCI process, replays moves, and formats SAN. Stockfish is the source of evaluations and principal variations. Source metadata, raw engine output, replay-derived facts, and ChessBud interpretation are stored as distinct kinds of information.

## Approach 1: Stockfish analysis and replay

### What we hoped it would do

We first expected Stockfish analysis of puzzle and game positions to provide details that could explain what a puzzle should teach: what matters in the position, why it matters, and evidence for a learner-facing observation prompt. The experiment tested whether engine lines plus replay could support that conversion.

### What it actually provided

Stockfish returned evaluations, ranked candidate moves, and principal variation (PV) lines. The runner recorded score, win/draw/loss estimate, depth, nodes, timing, and UCI/SAN moves. Replaying the PVs let the code verify concrete events such as checks, captures, and checkmate.

Those are useful chess facts, but Stockfish did not explain a strategic concept or a teaching point. A line can show that a move checks or mates; it does not tell us that a position illustrates an outpost, weak square, king-safety issue, or other book concept. Source puzzle themes can provide clues, but a theme label does not itself establish what a learner should notice.

### Sample and experiment

The three records were:

| Puzzle | Source themes | Displayed position |
|---|---|---|
| `00sHx` | mate, mateIn2, middlegame, short | White to move; source game `yyznGmXs` |
| `DOTn5` | advantage, defensiveMove, middlegame, quietMove, veryLong | Black to move; source game `AOCvMkRL` |
| `00sJ9` | advantage, attraction, fork, middlegame, sacrifice, veryLong | Black to move; source game `gyFeQsOE` |

The exact source and displayed FENs, puzzle IDs, solution moves, themes, and provenance are in `data/positions.json`.

The tested executable identified itself as Stockfish 19 on macOS arm64. Searches used one thread, a 64 MB hash, WDL enabled, and MultiPV 1, 3, or 5. Each position was searched with both `go depth 10` and `go nodes 100000`, for 18 searches total. The recorded results are local to this engine build and these settings.

| Puzzle | MultiPV | Depth 10: score / first move / seconds | 100k nodes: score / first move / depth / seconds |
|---|---:|---|---|
| `00sHx` | 1 | mate 2 / Be6+ / 0.005 | mate 2 / Be6+ / 245 / 0.014 |
| `00sHx` | 3 | mate 2 / Be6+ / 0.008 | mate 2 / Be6+ / 17 / 0.168 |
| `00sHx` | 5 | mate 2 / Be6+ / 0.014 | mate 2 / Be6+ / 13 / 0.175 |
| `DOTn5` | 1 | +206 cp / Qd2+ / 0.007 | +41 cp / Qd2+ / 16 / 0.154 |
| `DOTn5` | 3 | +220 cp / Qd2+ / 0.070 | +47 cp / Qd2+ / 12 / 0.145 |
| `DOTn5` | 5 | +216 cp / Qd2+ / 0.136 | +226 cp / Qd2+ / 11 / 0.141 |
| `00sJ9` | 1 | +353 cp / Re1+ / 0.006 | +383 cp / Re1+ / 16 / 0.188 |
| `00sJ9` | 3 | +343 cp / Re1+ / 0.018 | +411 cp / Re1+ / 15 / 0.158 |
| `00sJ9` | 5 | +314 cp / Re1+ / 0.017 | +396 cp / Re1+ / 14 / 0.161 |

Scores are from the root side-to-move perspective. Full PVs and engine metadata are in the JSON results. The first move stayed the same across settings for each of these three positions, but scores and line lengths were not uniformly stable. `DOTn5` changed substantially in estimated advantage between settings, and its MultiPV 1 line at the node limit was short. MultiPV exposed alternatives but increased runtime in some depth-limited searches.

### Conversion outcomes

The converter used intentionally narrow rules. It did not try to classify all chess concepts.

| Puzzle | Draft outcome | What the evidence supported | Result |
|---|---|---|---|
| `00sHx` | Tap the mating square | The PV `Be6+ Kd8 Qf8#` replays to checkmate on f8 and matches the source solution. | Supported for this sample and line. The pedagogical framing is still an interpretation. |
| `DOTn5` | Possible source-tagged quiet move | The source has a `quietMove` theme, but the engine's first move is `Qd2+`, a check. The theme may apply later in the long source line; the engine does not explain it. | Uncertain; no prompt or tap target emitted. |
| `00sJ9` | Possible “several plans” observation | At the 100k-node MultiPV 5 setting, the five root scores span about 1,204 cp. This does not show several similarly good choices. | Unsupported for an ambiguity lesson; no prompt emitted. |

This demonstrates the boundary of the first approach: engine output and replay can support concrete board events, but they do not supply the concept explanation needed for most observation puzzles.

## Approach 2: Qwen with a book-based concept guide

### Why we explored it

After the Stockfish experiment, we explored whether Qwen could propose the missing concept-level interpretation. The concept guide was based on ideas from Jeremy Silman’s *How to Reassess Your Chess*. The model would be asked to find candidate positions from games that might illustrate a concept and explain its proposed evidence. The guide was intended as prompt context, not training data; no model training or fine-tuning was part of the experiment.

The proposed division of work was:

1. Chess software parses positions and supplies verified board facts and legal-move facts.
2. Qwen proposes candidate positions and book concepts without being given the intended answer square.
3. Code and relevant Stockfish analysis check concrete claims and lines.
4. A later step could draft an observation-first, tap-based puzzle, with a person reviewing whether it is useful for learners.

Qwen3 30B A3B was selected for an informal local trial. No integration code or game-scanning pipeline was implemented.

### Manual outpost trial

The trial used this position, with Black to move:

```text
2r2rk1/pp1qppb1/4b1p1/n2pP2p/2nP1BP1/1BNN1P1P/PP2Q3/R2R2K1 b - - 2 18
```

In the first prompt, Qwen received the FEN and an outpost definition. It proposed c5 but misread the board, including identifying the white pawn on d4 as a black pawn. After being challenged, it corrected part of its reasoning and noted that Black's b7 pawn can advance to b6 and attack c5.

In the next prompt, Qwen received a textual board representation and was asked to find outpost candidates without a target square supplied. It proposed d6 and correctly identified that the square was empty. It did not establish which side's knight could use it, whether that knight could realistically reach and hold it, or what useful influence it would have. The answer remained uncertain and did not establish a useful outpost puzzle.

### What this trial established

The FEN prompt exposed board-reading errors. Providing structured board facts may reduce that problem, but the second answer did not show reliable strategic matching or candidate validation. These were informal prompt trials on one position, not a benchmark; they do not establish general Qwen reliability. No proposed candidate should be treated as a validated puzzle.

## Why the POC is on hold

The two approaches exposed different gaps. Stockfish gave evaluations and lines but not the book-based explanation needed for a teaching prompt. Qwen could be asked to propose that explanation, but the one-position trial showed a FEN-reading mistake and an unsupported follow-up candidate. We did not measure precision, omissions, or educational usefulness on a reviewed set.

The next useful evaluation, if resumed, is a small human-reviewed set covering multiple middlegame concepts. For every position, compare Qwen proposals with board facts generated by a chess library and relevant Stockfish evidence, record false positives and omissions, and have an educator judge whether a tap-based prompt teaches the intended idea. Keep model output, source metadata, engine evidence, replay-derived facts, and learner-facing interpretation separate. Do not scale game filtering or consider fine-tuning before evaluating that baseline.

## Running the implemented CLI experiment

On macOS with Homebrew:

```sh
brew install stockfish
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python analyze.py
python convert.py
```

If Stockfish is not on `PATH`, pass its path with `python analyze.py --engine /path/to/stockfish` or set `STOCKFISH`.

## Boundaries and open questions

- This is a proof of concept, not a production app or general concept classifier.
- The three puzzle records are a small tactical sample and do not test a broad positional curriculum.
- Stockfish scores and PVs are chess evidence, not pedagogical labels.
- The Qwen exploration is paused and has no implementation in this repository.
- Human review is needed to decide whether an observation prompt is useful to a learner.
- Android packaging, engine licensing obligations, supported device ABIs, and on-device performance were not tested or settled by this CLI POC.
