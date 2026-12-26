# Stockfish to ChessBud observation POC

## Scope and setup

This CLI POC analyzes a small, frozen set of three Lichess puzzle records with a local Stockfish executable, replays the returned principal variations (PVs), and drafts tap-based observation candidates. It does not contact Lichess at runtime or load the Lichess puzzle database. `python-chess` handles FEN validation, UCI process control, move replay, and SAN formatting; all evaluations and PV choices come from Stockfish.

From the repository root:

```sh
brew install stockfish
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python analyze.py
python convert.py
```

For a nonstandard engine path, use `python analyze.py --engine /path/to/stockfish` or `STOCKFISH=/path/to/stockfish python analyze.py`.

`analyze.py` writes [`../results/stockfish_experiments.json`](../results/stockfish_experiments.json). `convert.py` reads that file and writes [`../results/puzzle_candidates.json`](../results/puzzle_candidates.json). The runner stores every requested PV line, UCI and SAN line, evaluation, WDL, depth, nodes, and timing. It also stores the exposed engine options and UCI setup/search commands.

## Engine and UCI setup

The tested executable identified itself as **Stockfish 19**, installed by Homebrew on macOS arm64. The executable was about 95 MB. The runner used Python 3.9.6 and the pinned `python-chess==1.999` distribution (module version 1.11.2). Analysis was run locally with one thread, 64 MB hash, and WDL enabled. No tablebases were configured. Homebrew’s unversioned formula can move to a later Stockfish release; the runner records the identity it actually uses, so comparisons should use the same Stockfish 19 build.

The engine exposed these options:

`Debug Log File`, `NumaPolicy`, `Threads`, `Hash`, `Clear Hash`, `Ponder`, `MultiPV`, `Skill Level`, `Move Overhead`, `nodestime`, `UCI_Chess960`, `UCI_LimitStrength`, `UCI_Elo`, `UCI_ShowWDL`, `SyzygyPath`, `SyzygyProbeDepth`, `Syzygy50MoveRule`, `SyzygyProbeLimit`, and `EvalFile`.

The analysis configured only `Threads=1`, `Hash=64`, `UCI_ShowWDL=true`, and MultiPV 1, 3, or 5 for a given run. `Skill Level` and `UCI_Elo` were exposed by this build but not changed. The two exact search limits were `go depth 10` and `go nodes 100000`. Each run used the learner-visible FEN, reset the UCI game, and recorded the equivalent `position fen`, `setoption`, and `go` commands. WDL was available and stored as wins/draws/losses per 1,000 from the root side-to-move perspective.

Scores in this report are also normalized to the **side to move in the supplied root FEN**. `cp +206` means the engine evaluates the root side as ahead by 2.06 pawns; `mate 2` means the root side can force mate in two moves. WDL values are engine estimates, not probabilities of a guaranteed result.

## Frozen Lichess sample

Lichess puzzle records store a FEN before a setup move. Lichess documents that the first UCI move in `Moves` is applied to form the puzzle shown to the learner; the solution starts with the second listed move. This POC preserves both the source record and the displayed position, and only sends `display_fen` to Stockfish. The database export is CC0 according to [Lichess’s open database page](https://database.lichess.org/#puzzles). The FENs, IDs, URLs, themes, source lines, ratings, and licenses are frozen in [`../data/positions.json`](../data/positions.json).

| Puzzle | Source themes | Displayed side/FEN | Provenance |
|---|---|---|---|
| `00sHx` | mate, mateIn2, middlegame, short | White — `q5nr/1ppknQpp/3p4/1P2p3/4P3/B1PP1b2/B5PP/5K2 w - - 1 18` | Lichess database sample, source game [yyznGmXs](https://lichess.org/yyznGmXs/black#34), [puzzle](https://lichess.org/training/00sHx), CC0. Source solution: `a2e6 d7d8 f7f8`. |
| `DOTn5` | advantage, defensiveMove, middlegame, quietMove, veryLong | Black — `r2k3r/pp4p1/n7/q4Q2/3pn1P1/B3P2P/PP2KP2/R4B1R b - - 0 19` | Lichess record reproduced in a [Lichess forum post](https://lichess.org/forum/general-chess-discussion/who-has-the-highest-rating-in-puzzles-2?page=2), source game [AOCvMkRL](https://lichess.org/AOCvMkRL#37), [puzzle](https://lichess.org/training/DOTn5), CC0. Source solution begins `a5d2 e2f3`. |
| `00sJ9` | advantage, attraction, fork, middlegame, sacrifice, veryLong | Black — `r3r1k1/p4ppp/2p2n2/1p6/3P1qb1/2NQ2R1/PPB2PP1/R1B3K1 b - - 6 18` | Lichess database sample, source game [gyFeQsOE](https://lichess.org/gyFeQsOE#35), [puzzle](https://lichess.org/training/00sJ9), CC0. Source solution begins `e8e1 g1h2 e1c1`. |

## Engine comparison

The table shows rank 1 for each search. All scores use the root side-to-move perspective. Runtime is wall-clock seconds for the full requested MultiPV run. Full PVs for all ranks are in the JSON result.

| Position | MultiPV | Depth 10: score / first move / sec | 100k nodes: score / first move / depth / sec |
|---|---:|---|---|
| `00sHx` | 1 | mate 2 / Be6+ / 0.005 | mate 2 / Be6+ / 245 / 0.014 |
| `00sHx` | 3 | mate 2 / Be6+ / 0.008 | mate 2 / Be6+ / 17 / 0.168 |
| `00sHx` | 5 | mate 2 / Be6+ / 0.014 | mate 2 / Be6+ / 13 / 0.175 |
| `DOTn5` | 1 | cp +206 / Qd2+ / 0.007 | cp +41 / Qd2+ / 16 / 0.154 |
| `DOTn5` | 3 | cp +220 / Qd2+ / 0.070 | cp +47 / Qd2+ / 12 / 0.145 |
| `DOTn5` | 5 | cp +216 / Qd2+ / 0.136 | cp +226 / Qd2+ / 11 / 0.141 |
| `00sJ9` | 1 | cp +353 / Re1+ / 0.006 | cp +383 / Re1+ / 16 / 0.188 |
| `00sJ9` | 3 | cp +343 / Re1+ / 0.018 | cp +411 / Re1+ / 15 / 0.158 |
| `00sJ9` | 5 | cp +314 / Re1+ / 0.017 | cp +396 / Re1+ / 14 / 0.161 |

MultiPV 5 at 100k nodes returned these ranked alternatives:

| Position | Rank: score, first SAN move |
|---|---|
| `00sHx` | 1: mate 2, Be6+; 2: cp -393, gxf3; 3: cp -458, Qe6+; 4: cp -483, Bxd6; 5: cp -499, h3 |
| `DOTn5` | 1: cp +226, Qd2+; 2: cp -455, d3+; 3: cp -483, Nac5; 4: cp -553, Qxf5; 5: cp -615, Nec5 |
| `00sJ9` | 1: cp +396, Re1+; 2: cp -625, Qf5; 3: cp -696, Qd6; 4: cp -709, Qxg3; 5: cp -808, Qb8 |

### PV replay observations

- `00sHx`: `Be6+ Kd8 Qf8#`. Replay verifies the bishop gives check and the queen’s final move delivers checkmate. The source solution and engine PV match completely.
- `DOTn5`: At the 100k MultiPV 5 setting, the first PV begins `Qd2+ Kf3 Qxf2+ Kxe4 Qxe3+`. Replay shows a checking queen move followed by more checks and captures. At the 100k MultiPV 1 setting the reported PV is only `Qd2+ Kf3`, so the line depth is not stable even though the first move is.
- `00sJ9`: The first PV begins `Re1+ Kh2 Rxc1 Rxc1 Qh6+`. Replay shows a rook check and a rook exchange; later PV moves show further checks and captures. Rank 1 is strongly separated from other root moves in this analysis.

These are concrete board events. Terms such as “king safety weakness”, “attraction”, “best plan”, or child-facing explanation are not emitted by Stockfish; those require interpretation or source metadata.

## ChessBud conversion outcomes

The converter deliberately uses a narrow rule set: a replayed mating PV can support a tap on the mating square; a source quietMove tag without a clear corresponding quiet move stays uncertain; close MultiPV alternatives can support only an uncertain “several plans” candidate. It does not attempt to classify all chess concepts.

| Position | Candidate result | Interaction and evidence | Support |
|---|---|---|---|
| `00sHx` | Mating pattern | After viewing/replaying the forcing line, tap `f8`, where the queen finishes with `Qf8#`. The engine mate score, replayed checkmate, and full source-line match support the target. The prompt does not ask the learner to enter a move. | **Supported** for this sample and line. The child-facing wording and pedagogical framing are ChessBud interpretation. |
| `DOTn5` | Source-tagged quiet move | No tap target/prompt is emitted. The source tags `quietMove`, but its first solution move is `Qd2+`, a check. The theme may apply later in the long line. Stockfish’s PV corroborates only the initial continuation and does not explain the source theme. | **Uncertain**; identifying the later instructional move and why it matters needs source-aware interpretation. |
| `00sJ9` | “Several plans look reasonable” probe | No candidate prompt is emitted. The rank 1 PV starts `Re1+`; MultiPV 5 alternatives have root-side scores from +396 to -808 cp, a 1,204 cp span for these five and 1,092 cp among the top three. This does not evidence several similarly plausible plans. | **Unsupported** for an ambiguity lesson from this evidence. The source tags list multiple tactical motifs, but do not establish multiple equally good observations. |

The machine-readable candidates preserve source metadata separately from engine lines and replay-derived observations. The interpretation block marks wording and concepts as POC-authored. One limitation is explicit: these are Lichess tactical puzzles, so this set is not a test of a broad, quiet positional weakness curriculum.

## Cost and stability

- All runs used one thread and 64 MB hash. Each input was tested with MultiPV 1, 3, and 5 at depth 10 and 100,000 nodes: 18 total searches.
- The `go depth 10` runs took 0.005–0.136 seconds. The higher MultiPV run can examine many more nodes to finish the requested depth; `DOTn5` MultiPV 5 took 0.136 seconds versus 0.007 seconds at MultiPV 1.
- `go nodes 100000` runs took 0.014–0.188 seconds. Stockfish can stop below the requested node ceiling when it has solved a forced mate; `00sHx` MultiPV 1 completed at 16,717 nodes with mate in 2. MultiPV 3/5 reached about 100k nodes because they also searched alternatives.
- Rank 1’s first move stayed stable across both budgets and all three MultiPV values for all three samples. `00sHx` stayed mate in 2. `00sJ9` varied by about 30–68 cp across MultiPV/budget combinations while keeping `Re1+` first.
- `DOTn5` illustrates evaluation instability: MultiPV 1 changed from +206 cp at depth 10 to +41 cp at 100k nodes, and its reported line shortened from ten plies to two. At the 100k node limit, MultiPV 1 and 5 differed by 185 cp despite sharing `Qd2+`. WDL also changed substantially across those configurations. The first move was stable, but the estimated advantage and continuation were not.
- A surprising Stockfish `depth 245` was reported for the already-proven mate at `00sHx` with MultiPV 1 and the node limit. Its `seldepth` was 4 and PV was three plies. For this solved position, the engine’s mate score/PV and selective depth are more useful than interpreting the reported root depth as a 245-ply line.

For these three local positions, fixed node budgets were fast, but more search did not uniformly stabilize scores or longer lines. MultiPV helped expose losing alternatives, but raised depth-limited runtime substantially. It did not improve the conversion enough to justify always using MultiPV 5 for a first learner-facing candidate. A practical later design could use MultiPV 1 as a cheap pass and request more lines only when the conversion needs evidence of close alternatives.

## Proposed data shape

The analysis result should keep engine evidence and educational interpretation as separate fields. A compact shape is:

```json
{
  "position": {"fen": "...", "sideToMove": "white", "source": {"provider": "lichess", "id": "...", "themes": [], "solutionUci": []}},
  "engine": {"name": "Stockfish 19", "options": {"Threads": 1, "Hash": 64, "UCI_ShowWDL": true}},
  "search": {"multipv": 3, "limit": {"nodes": 100000}, "elapsedSeconds": 0.15},
  "lines": [{"rank": 1, "score": {"perspective": "rootSideToMove", "type": "centipawns", "value": 226}, "wdl": {"wins": 998, "draws": 2, "losses": 0}, "pvUci": [], "pvSan": [], "depth": 11, "nodes": 100035}],
  "derivedEvidence": [{"kind": "check", "ply": 1, "san": "Qd2+"}],
  "candidate": {"type": "observation", "prompt": null, "response": {"type": "tap_square", "acceptedTargets": []}, "supportStatus": "uncertain", "interpretation": "..."}
}
```

The full output files add exact FENs and UCI commands, selective depth, line replay events, source solution comparison, and support explanations. No production database schema is proposed here.

## Validation performed

- The runner validated that each source FEN is legal, the source setup move is legal, and applying it exactly reproduces the recorded displayed FEN.
- The runner validated every recorded source solution move as legal from the displayed position.
- The completed result contains 18 runs, with 1, 3, and 5 PVs for each requested MultiPV setting and budget. Each returned PV was replayed to produce SAN and derived facts.
- The converter produced one supported, one uncertain, and one unsupported sample outcome. JSON parsing and schema-key checks passed after generation.
- This is sample validation, not a broad correctness test suite; the converter’s rules are intentionally narrow and the conclusions should not be generalized from three positions.

## Android packaging and licensing questions

Stockfish is GPLv3. Its official repository says a distributed Stockfish binary must include the GPL license and the full corresponding source, or a pointer to the source that can generate the exact binary; changes to Stockfish source must also be made available under GPLv3. The same repository notes the embedded NNUE network and that the network was trained using data provided by Leela Chess Zero under ODbL. See the [official Stockfish repository/license notes](https://github.com/official-stockfish/Stockfish) and [official download/build documentation](https://official-stockfish.github.io/docs/stockfish-wiki/Download-and-usage.html).

Before shipping inside ChessBud, review GPLv3 obligations for the exact distribution and how the engine is packaged/launched, and review the NNUE network’s separate ODbL provenance. Include license notices and corresponding source/materials required for the exact Android engine build. The POC does not settle whether a particular app packaging or linking arrangement is compliant.

Engineering work for Android would also need architecture-specific native binaries (at minimum the device ABIs ChessBud supports), executable extraction/launch behavior, NNUE asset size, process lifecycle, cancellation, battery/thermal limits, and on-device latency measurements. This POC’s 95 MB macOS executable is not an Android package-size estimate.

## Recommendation and open questions

The strongest next ChessBud step is a small human-reviewed conversion experiment: take a few source puzzles, display the exact FEN, show an observation prompt with a tap target, and have a chess educator review whether the child’s response reveals a useful idea. Do not generate child-facing lessons from engine score or theme labels alone.

Open questions for that next step:

- Should an observation prompt be allowed to use the source solution/theme, or must it be supported by engine replay facts alone?
- How should ChessBud handle a source theme that applies later in a long line, as with `DOTn5`?
- What score stability or MultiPV agreement is enough to mark a candidate supported?
- Are tactical Lichess puzzle records sufficient for this first experiment, or should the next sample include positions curated by ChessBud educators for positional observations?
- Which Android ABIs, minimum devices, app licensing model, and engine distribution approach must be supported?
