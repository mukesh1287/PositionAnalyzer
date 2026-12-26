#!/usr/bin/env python3
"""Run bounded Stockfish UCI experiments over the recorded POC positions."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Any

import chess
import chess.engine


ROOT = Path(__file__).resolve().parent
POSITIONS_PATH = ROOT / "data" / "positions.json"
DEFAULT_OUTPUT = ROOT / "results" / "stockfish_experiments.json"
MULTIPV_VALUES = (1, 3, 5)
SEARCH_BUDGETS = (
    {"kind": "depth", "value": 10},
    {"kind": "nodes", "value": 100000},
)
THREADS = 1
HASH_MB = 64


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", default=os.environ.get("STOCKFISH", "stockfish"),
                        help="Stockfish executable path (default: STOCKFISH env or PATH)")
    parser.add_argument("--positions", type=Path, default=POSITIONS_PATH)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def resolve_engine(value: str) -> str:
    found = shutil.which(value)
    if found:
        return found
    candidate = Path(value).expanduser()
    if candidate.is_file() and os.access(candidate, os.X_OK):
        return str(candidate.resolve())
    raise FileNotFoundError(f"Stockfish executable not found: {value}")


def board_for(fen: str) -> chess.Board:
    board = chess.Board(fen)
    if not board.is_valid():
        raise ValueError(f"Invalid position FEN: {fen} (status={board.status()})")
    return board


def validate_sample(position: dict[str, Any]) -> chess.Board:
    source = position["source"]
    source_board = board_for(source["record_fen_before_setup"])
    setup = chess.Move.from_uci(source["setup_move_uci"])
    if setup not in source_board.legal_moves:
        raise ValueError(f"Illegal setup move for {position['id']}: {setup.uci()}")
    source_board.push(setup)
    displayed = board_for(position["display_fen"])
    if source_board.fen() != displayed.fen():
        raise ValueError(f"Displayed FEN does not match setup move for {position['id']}")
    expected_turn = chess.WHITE if position["side_to_study"] == "white" else chess.BLACK
    if displayed.turn != expected_turn:
        raise ValueError(f"side_to_study disagrees with displayed FEN for {position['id']}")
    solution_board = displayed.copy()
    for move_uci in source["solution_uci"]:
        move = chess.Move.from_uci(move_uci)
        if move not in solution_board.legal_moves:
            raise ValueError(f"Illegal source solution move for {position['id']}: {move_uci}")
        solution_board.push(move)
    return displayed


def material(board: chess.Board, color: chess.Color) -> int:
    values = {
        chess.PAWN: 1,
        chess.KNIGHT: 3,
        chess.BISHOP: 3,
        chess.ROOK: 5,
        chess.QUEEN: 9,
    }
    return len(board.pieces(chess.PAWN, color)) + sum(
        values[piece.piece_type]
        for piece in board.piece_map().values()
        if piece.color == color and piece.piece_type not in (chess.PAWN, chess.KING)
    )


def replay_facts(board: chess.Board, pv: list[chess.Move]) -> list[dict[str, Any]]:
    """Emit only mechanical facts visible while replaying the selected PV."""
    facts: list[dict[str, Any]] = []
    initial_material = {"white": material(board, chess.WHITE), "black": material(board, chess.BLACK)}
    replay = board.copy()
    for ply, move in enumerate(pv, start=1):
        mover = "white" if replay.turn == chess.WHITE else "black"
        san = replay.san(move)
        captured = replay.piece_at(move.to_square)
        if replay.is_en_passant(move):
            captured = chess.Piece(chess.PAWN, not replay.turn)
        gives_check = replay.gives_check(move)
        is_capture = replay.is_capture(move)
        captured_name = chess.piece_name(captured.piece_type) if captured else None
        replay.push(move)
        event: dict[str, Any] = {
            "ply": ply,
            "side": mover,
            "uci": move.uci(),
            "san": san,
            "capture": is_capture,
            "captured_piece": captured_name,
            "gives_check": gives_check,
        }
        if is_capture or gives_check or replay.is_checkmate():
            facts.append(event)
        if replay.is_checkmate():
            facts.append({"fact": "checkmate_on_replayed_line", "after_ply": ply})
            break
    final_material = {"white": material(replay, chess.WHITE), "black": material(replay, chess.BLACK)}
    if initial_material != final_material:
        facts.append({"fact": "material_count_at_pv_end", "initial": initial_material, "final": final_material})
    if not facts:
        facts.append({"fact": "no_capture_or_check_in_replayed_pv", "plies_replayed": len(pv)})
    return facts


def score_data(info: dict[str, Any], turn: chess.Color) -> dict[str, Any]:
    score = info.get("score")
    if score is None:
        evaluation: dict[str, Any] = {"type": "unavailable"}
    else:
        pov_score = score.pov(turn)
        mate = pov_score.mate()
        evaluation = {
            "perspective": "side_to_move_at_root",
            "side": "white" if turn == chess.WHITE else "black",
            "type": "mate" if mate is not None else "centipawns",
            "value": mate if mate is not None else pov_score.score(),
            "normalized_score_text": f"mate {mate}" if mate is not None else f"cp {pov_score.score()}",
        }
    wdl = info.get("wdl")
    wdl_data = None
    if wdl is not None:
        pov_wdl = wdl.pov(turn)
        wdl_data = {
            "perspective": "side_to_move_at_root",
            "wins": pov_wdl.wins,
            "draws": pov_wdl.draws,
            "losses": pov_wdl.losses,
            "unit": "per_1000_games",
        }
    return {"evaluation": evaluation, "wdl": wdl_data}


def pv_data(board: chess.Board, info: dict[str, Any], rank: int) -> dict[str, Any]:
    pv = info.get("pv", [])
    replay = board.copy()
    uci_moves: list[str] = []
    san_moves: list[str] = []
    for move in pv:
        if move not in replay.legal_moves:
            break
        uci_moves.append(move.uci())
        san_moves.append(replay.san(move))
        replay.push(move)
    return {
        "rank": rank,
        **score_data(info, board.turn),
        "pv_uci": uci_moves,
        "pv_san": san_moves,
        "first_move_uci": uci_moves[0] if uci_moves else None,
        "first_move_san": san_moves[0] if san_moves else None,
        "completed_depth": info.get("depth"),
        "selective_depth": info.get("seldepth"),
        "nodes": info.get("nodes"),
        "elapsed_seconds": info.get("time"),
        "replay_facts": replay_facts(board, pv[:len(uci_moves)]),
    }


def engine_options(engine: chess.engine.SimpleEngine) -> dict[str, Any]:
    return {
        name: {
            "type": option.type,
            "default": option.default,
            "min": option.min,
            "max": option.max,
            "var": list(option.var) if option.var else None,
        }
        for name, option in engine.options.items()
    }


def run() -> int:
    args = parse_args()
    engine_path = resolve_engine(args.engine)
    positions = json.loads(args.positions.read_text(encoding="utf-8"))
    output_runs = []
    engine = chess.engine.SimpleEngine.popen_uci(engine_path, timeout=120.0)
    try:
        engine_identity = dict(engine.id)
        options = engine_options(engine)
        selected_options: dict[str, Any] = {}
        for name, value in (("Threads", THREADS), ("Hash", HASH_MB), ("UCI_ShowWDL", True)):
            if name in options:
                selected_options[name] = value
        if selected_options:
            engine.configure(selected_options)
        for position in positions:
            board = validate_sample(position)
            for multipv in MULTIPV_VALUES:
                for budget in SEARCH_BUDGETS:
                    limit = chess.engine.Limit(**{budget["kind"]: budget["value"]})
                    started = time.monotonic()
                    infos = engine.analyse(board, limit, multipv=multipv, game=object())
                    wall_elapsed = time.monotonic() - started
                    if isinstance(infos, dict):
                        infos = [infos]
                    lines = [pv_data(board, info, index + 1) for index, info in enumerate(infos)]
                    output_runs.append({
                        "position_id": position["id"],
                        "position_fen": board.fen(),
                        "side_to_move": "white" if board.turn == chess.WHITE else "black",
                        "multipv_requested": multipv,
                        "limit": budget,
                        "uci_position_command": f"position fen {board.fen()}",
                        "uci_setoption_commands": [
                            *[f"setoption name {key} value {value}" for key, value in selected_options.items()],
                            f"setoption name MultiPV value {multipv}",
                        ],
                        "uci_new_game_command": "ucinewgame",
                        "uci_go_command": f"go {budget['kind']} {budget['value']}",
                        "uci_options": selected_options,
                        "wall_elapsed_seconds": round(wall_elapsed, 6),
                        "lines": lines,
                    })
                    print(f"{position['id']}: MultiPV={multipv} {budget['kind']}={budget['value']} "
                          f"{wall_elapsed:.3f}s", flush=True)
    finally:
        engine.quit()

    output = {
        "schema_version": "0.1",
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "engine": {
            "path": engine_path,
            "identity": engine_identity,
            "options_exposed": options,
            "configured_options": selected_options,
            "prohibited_weakening_options_used": [],
        },
        "runner": {
            "python": sys.version.split()[0],
            "python_chess": chess.__version__,
            "threads": THREADS,
            "hash_mb": HASH_MB,
            "multi_pv_values": list(MULTIPV_VALUES),
            "search_budgets": list(SEARCH_BUDGETS),
        },
        "positions": positions,
        "runs": output_runs,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(run())
    except (FileNotFoundError, ValueError, chess.engine.EngineError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2)
