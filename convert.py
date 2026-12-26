#!/usr/bin/env python3
"""Convert a recorded Stockfish result into draft tap-observation candidates."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import chess


ROOT = Path(__file__).resolve().parent
DEFAULT_ANALYSIS = ROOT / "results" / "stockfish_experiments.json"
DEFAULT_OUTPUT = ROOT / "results" / "puzzle_candidates.json"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analysis", type=Path, default=DEFAULT_ANALYSIS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def cp_score(line: dict[str, Any]) -> int | None:
    evaluation = line.get("evaluation", {})
    return evaluation.get("value") if evaluation.get("type") == "centipawns" else None


def line_summary(line: dict[str, Any]) -> dict[str, Any]:
    return {
        "rank": line["rank"],
        "score": line["evaluation"],
        "wdl": line.get("wdl"),
        "firstMoveUci": line.get("first_move_uci"),
        "firstMoveSan": line.get("first_move_san"),
        "pvUci": line.get("pv_uci", []),
        "pvSan": line.get("pv_san", []),
        "completedDepth": line.get("completed_depth"),
        "nodes": line.get("nodes"),
        "elapsedSeconds": line.get("elapsed_seconds"),
        "replayFacts": line.get("replay_facts", []),
    }


def preferred_run(runs: list[dict[str, Any]], position_id: str, multipv: int) -> dict[str, Any] | None:
    matches = [
        run for run in runs
        if run["position_id"] == position_id
        and run["multipv_requested"] == multipv
        and run["limit"] == {"kind": "nodes", "value": 100000}
    ]
    return matches[0] if matches else None


def terminal_mate_square(fen: str, pv_uci: list[str]) -> tuple[str | None, str | None]:
    board = chess.Board(fen)
    for move_uci in pv_uci:
        move = chess.Move.from_uci(move_uci)
        if move not in board.legal_moves:
            return None, None
        san = board.san(move)
        board.push(move)
        if board.is_checkmate():
            return chess.square_name(move.to_square), san
    return None, None


def source_prefix_length(source_moves: list[str], engine_moves: list[str]) -> int:
    matched = 0
    for source_move, engine_move in zip(source_moves, engine_moves):
        if source_move != engine_move:
            break
        matched += 1
    return matched


def make_candidate(position: dict[str, Any], primary_run: dict[str, Any] | None,
                   multipv_run: dict[str, Any] | None, stability: dict[str, Any]) -> dict[str, Any]:
    source = position["source"]
    fen = position["display_fen"]
    side = position["side_to_study"]
    primary_lines = primary_run["lines"] if primary_run else []
    best = primary_lines[0] if primary_lines else None
    themes = source.get("themes", [])
    source_solution = source.get("solution_uci", [])
    prefix_length = source_prefix_length(source_solution, best.get("pv_uci", [])) if best else 0
    matched_source_line = prefix_length == len(source_solution) and prefix_length > 0
    mate_square, mate_san = terminal_mate_square(fen, best.get("pv_uci", [])) if best else (None, None)

    candidate: dict[str, Any] = {
        "positionFen": fen,
        "sideToStudy": side,
        "type": "observation",
        "concept": None,
        "prompt": None,
        "response": {"type": None, "acceptedTargets": []},
        "hints": [],
        "feedback": None,
        "supportStatus": "unsupported",
        "supportExplanation": "The available evidence did not meet a narrow conversion rule in this POC.",
        "evidence": {
            "sourceMetadata": source,
            "engineRun": {
                "multipvRequested": primary_run["multipv_requested"] if primary_run else None,
                "limit": primary_run["limit"] if primary_run else None,
                "engineLines": [line_summary(line) for line in primary_lines],
            },
            "derivedObservations": [fact for line in primary_lines for fact in line.get("replay_facts", [])],
            "sourceSolutionPrefixMovesMatchedPrimaryPv": prefix_length,
            "sourceSolutionFullyMatchedPrimaryPv": matched_source_line,
            "searchStability": stability,
            "interpretation": {
                "generatedBy": "POC conversion rules and authored child-facing wording",
                "sourceThemesUsedAsHints": themes,
                "stockfishDoesNotEmitPedagogicalLabels": True,
            },
        },
    }

    if best and mate_square and best.get("evaluation", {}).get("type") == "mate":
        matching = matched_source_line or any("mateIn2" in theme for theme in themes)
        candidate.update({
            "concept": "mating pattern",
            "prompt": "Follow the forcing line. Which square does White's queen reach to finish the game? Tap that square.",
            "response": {"type": "tap_square", "acceptedTargets": [mate_square]},
            "hints": ["Look at the final move of the checking sequence."],
            "feedback": f"The recorded line ends with {mate_san}, checkmate on {mate_square}.",
            "supportStatus": "supported" if matching else "uncertain",
            "supportExplanation": (
                "Stockfish reports a mate score and its replayed PV reaches checkmate; the source solution "
                "also matches the engine PV." if matching else
                "The engine PV reaches mate, but the source solution does not match the selected PV."
            ),
        })
    elif best and "quietMove" in themes and source_solution:
        first_source = source_solution[0]
        parsed = chess.Move.from_uci(first_source)
        board = chess.Board(fen)
        piece = board.piece_at(parsed.from_square)
        source_first_is_quiet = not board.is_capture(parsed) and not board.gives_check(parsed)
        if source_first_is_quiet:
            candidate.update({
                "concept": "quiet move (source-tagged)",
                "prompt": "Which black piece starts the quiet plan in this position? Tap that piece.",
                "response": {"type": "tap_square", "acceptedTargets": [chess.square_name(parsed.from_square)]},
                "hints": ["The source puzzle marks its first solution move as quiet."],
                "feedback": (
                    f"The source line starts with the {chess.piece_name(piece.piece_type)} on "
                    f"{chess.square_name(parsed.from_square)} moving quietly. Stockfish supplies a continuation, "
                    "but does not name the plan or explain why it matters."
                ),
                "supportStatus": "uncertain",
                "supportExplanation": (
                    "The interaction depends on the Lichess quietMove tag and solution. The engine line can "
                    "corroborate the continuation, but a quiet move by itself does not explain the strategic point."
                ),
            })
        else:
            candidate.update({
                "concept": "source-tagged quiet move",
                "prompt": None,
                "response": {"type": "tap_square", "acceptedTargets": []},
                "supportStatus": "uncertain",
                "supportExplanation": (
                    "The source tags this puzzle quietMove, but the first solution move is a check. The theme may "
                    "refer to a later move; this POC does not infer which later move carries the theme or why it matters."
                ),
                "evidence": {
                    **candidate["evidence"],
                    "derivedObservations": [
                        *candidate["evidence"]["derivedObservations"],
                        {"fact": "source_first_solution_move_gives_check", "moveUci": first_source},
                    ],
                },
            })
    elif best and multipv_run and len(multipv_run["lines"]) >= 3:
        multipv_lines = multipv_run["lines"][:3]
        first_moves = {line.get("first_move_uci") for line in multipv_lines}
        cp_values = [cp_score(line) for line in multipv_lines]
        if len(first_moves) > 1 and all(value is not None for value in cp_values):
            spread = max(cp_values) - min(cp_values)
            if spread <= 150:
                candidate.update({
                    "type": "observation_choice",
                    "concept": "multiple plausible plans",
                    "prompt": "The engine found several close options. Tap ‘several plans look reasonable’ if no single plan stands out from these lines.",
                    "response": {
                        "type": "predefined_choice",
                        "acceptedTargets": ["several plans look reasonable"],
                        "choices": ["one clear forced idea", "several plans look reasonable"],
                    },
                    "hints": [],
                    "feedback": (
                        f"The top three lines start with {', '.join(sorted(first_moves))} and their scores are "
                        f"within {spread} centipawns at this budget. That is evidence of engine choice diversity, "
                        "not proof that the plans are equally good or equally instructive."
                    ),
                    "supportStatus": "uncertain",
                    "supportExplanation": "Distinct top lines are close in this bounded search, but their educational meaning is not established.",
                })
            else:
                candidate["supportExplanation"] = (
                    f"The top three lines are not close: their side-to-move scores span {spread} centipawns. "
                    "This run does not support presenting several plans as similarly plausible."
                )
                candidate["evidence"]["conversionFailure"] = "no_close_alternative_pvs_for_ambiguous_plan_prompt"

    return candidate


def convert(document: dict[str, Any]) -> dict[str, Any]:
    candidates = []
    for position in document["positions"]:
        base = preferred_run(document["runs"], position["id"], 1)
        broad = preferred_run(document["runs"], position["id"], 5)
        smaller = next((run for run in document["runs"] if run["position_id"] == position["id"]
                        and run["multipv_requested"] == 1
                        and run["limit"] == {"kind": "depth", "value": 10}), None)
        base_best = base["lines"][0] if base and base["lines"] else None
        small_best = smaller["lines"][0] if smaller and smaller["lines"] else None
        stability = {
            "comparison": "MultiPV 1 depth 10 vs MultiPV 1 nodes 100000",
            "firstMoveStable": bool(base_best and small_best and base_best.get("first_move_uci") == small_best.get("first_move_uci")),
            "depth10FirstMove": small_best.get("first_move_uci") if small_best else None,
            "nodes100000FirstMove": base_best.get("first_move_uci") if base_best else None,
            "depth10Score": small_best.get("evaluation") if small_best else None,
            "nodes100000Score": base_best.get("evaluation") if base_best else None,
        }
        candidates.append(make_candidate(position, base, broad, stability))
    return {
        "schemaVersion": "0.1",
        "conversionPolicy": "Narrow evidence-driven rules; no general chess-concept classifier.",
        "candidates": candidates,
    }


def main() -> int:
    args = parse_args()
    document = json.loads(args.analysis.read_text(encoding="utf-8"))
    converted = convert(document)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(converted, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
