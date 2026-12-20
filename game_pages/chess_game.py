import base64
import random
import time
import chess
import chess.pgn
import chess.svg
import streamlit as st

from data_store import append_row, make_id, today_iso
from ui_kit import render_action_toolbar

PIECE_VALUES = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 330,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 20000,
}

KOTH_SQUARES = {chess.D4, chess.E4, chess.D5, chess.E5}

PAWN_PST = [
    0, 0, 0, 0, 0, 0, 0, 0,
    50, 50, 50, 50, 50, 50, 50, 50,
    10, 10, 20, 30, 30, 20, 10, 10,
    5, 5, 10, 25, 25, 10, 5, 5,
    0, 0, 0, 20, 20, 0, 0, 0,
    5, -5, -10, 0, 0, -10, -5, 5,
    5, 10, 10, -20, -20, 10, 10, 5,
    0, 0, 0, 0, 0, 0, 0, 0,
]

KNIGHT_PST = [
    -50, -40, -30, -30, -30, -30, -40, -50,
    -40, -20, 0, 0, 0, 0, -20, -40,
    -30, 0, 10, 15, 15, 10, 0, -30,
    -30, 5, 15, 20, 20, 15, 5, -30,
    -30, 0, 15, 20, 20, 15, 0, -30,
    -30, 5, 10, 15, 15, 10, 5, -30,
    -40, -20, 0, 5, 5, 0, -20, -40,
    -50, -40, -30, -30, -30, -30, -40, -50,
]

BISHOP_PST = [
    -20, -10, -10, -10, -10, -10, -10, -20,
    -10, 0, 0, 0, 0, 0, 0, -10,
    -10, 0, 5, 10, 10, 5, 0, -10,
    -10, 5, 5, 10, 10, 5, 5, -10,
    -10, 0, 10, 10, 10, 10, 0, -10,
    -10, 10, 10, 10, 10, 10, 10, -10,
    -10, 5, 0, 0, 0, 0, 5, -10,
    -20, -10, -10, -10, -10, -10, -10, -20,
]

ROOK_PST = [
    0, 0, 0, 0, 0, 0, 0, 0,
    5, 10, 10, 10, 10, 10, 10, 5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    0, 0, 0, 5, 5, 0, 0, 0,
]

QUEEN_PST = [
    -20, -10, -10, -5, -5, -10, -10, -20,
    -10, 0, 0, 0, 0, 0, 0, -10,
    -10, 0, 5, 5, 5, 5, 0, -10,
    -5, 0, 5, 5, 5, 5, 0, -5,
    0, 0, 5, 5, 5, 5, 0, -5,
    -10, 5, 5, 5, 5, 5, 0, -10,
    -10, 0, 5, 0, 0, 0, 0, -10,
    -20, -10, -10, -5, -5, -10, -10, -20,
]

KING_PST = [
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -20, -30, -30, -40, -40, -30, -30, -20,
    -10, -20, -20, -20, -20, -20, -20, -10,
    20, 20, 0, 0, 0, 0, 20, 20,
    20, 30, 10, 0, 0, 10, 30, 20,
]

PST_MAP = {
    chess.PAWN: PAWN_PST,
    chess.KNIGHT: KNIGHT_PST,
    chess.BISHOP: BISHOP_PST,
    chess.ROOK: ROOK_PST,
    chess.QUEEN: QUEEN_PST,
    chess.KING: KING_PST,
}

MATE_SCORE = 99999


class _SearchTimeout(Exception):
    pass


def _active_rules_list(rules: dict) -> list[str]:
    out = []
    if rules.get("chess960"):
        out.append("Chess960 (Fischer Random)")
    if rules.get("koth"):
        out.append("King of the Hill")
    if rules.get("three_check"):
        out.append("Three-Check")
    if rules.get("no_castling"):
        out.append("No Castling")
    return out


def _count_checks_given(board: chess.Board) -> tuple[int, int]:
    tmp = chess.Board(board.root().fen(), chess960=board.chess960)
    w_chk = b_chk = 0
    for mv in board.move_stack:
        mover = tmp.turn
        tmp.push(mv)
        if tmp.is_check():
            if mover == chess.WHITE:
                w_chk += 1
            else:
                b_chk += 1
    return w_chk, b_chk


def _king_dist_to_hill(sq: int | None) -> int:
    if sq is None:
        return 7
    f, r = chess.square_file(sq), chess.square_rank(sq)
    return min(max(abs(f - chess.square_file(h)), abs(r - chess.square_rank(h))) for h in KOTH_SQUARES)


def _evaluate_white(board: chess.Board, rules: dict, w_chk: int, b_chk: int) -> int:
    score = 0
    for sq, piece in board.piece_map().items():
        val = PIECE_VALUES[piece.piece_type]
        pst = PST_MAP[piece.piece_type]
        if piece.color == chess.WHITE:
            score += val + (0 if (rules.get("koth") and piece.piece_type == chess.KING) else pst[chess.square_mirror(sq)])
        else:
            score -= val + (0 if (rules.get("koth") and piece.piece_type == chess.KING) else pst[sq])

    if rules.get("koth"):
        score += (_king_dist_to_hill(board.king(chess.BLACK)) - _king_dist_to_hill(board.king(chess.WHITE))) * 35
    if rules.get("three_check"):
        score += (w_chk - b_chk) * 180
    return score


def _move_order_score(board: chess.Board, move: chess.Move, rules: dict) -> int:
    sc = 0
    if board.is_capture(move):
        victim = board.piece_at(move.to_square)
        attacker = board.piece_at(move.from_square)
        v_val = PIECE_VALUES[victim.piece_type] if victim else 100
        a_val = PIECE_VALUES[attacker.piece_type] if attacker else 100
        sc += 10000 + (v_val * 10 - a_val)
    if move.promotion:
        sc += 9000 + PIECE_VALUES.get(move.promotion, 0)
    if board.gives_check(move):
        sc += 2500 if rules.get("three_check") else 500
    if rules.get("koth") and move.to_square in KOTH_SQUARES:
        pc = board.piece_at(move.from_square)
        if pc and pc.piece_type == chess.KING:
            sc += 20000
    return sc


def _negamax(board: chess.Board, depth: int, alpha: int, beta: int, ply: int, deadline: float, rules: dict, w_chk: int, b_chk: int) -> int:
    if time.monotonic() > deadline:
        raise _SearchTimeout()
    if rules.get("koth") and board.king(not board.turn) in KOTH_SQUARES:
        return -MATE_SCORE + ply
    if rules.get("three_check") and (w_chk >= 3 or b_chk >= 3):
        return -MATE_SCORE + ply
    if board.is_checkmate():
        return -MATE_SCORE + ply
    if board.is_stalemate() or board.is_insufficient_material() or board.is_seventyfive_moves() or board.is_fivefold_repetition():
        return 0
    if depth == 0:
        ev = _evaluate_white(board, rules, w_chk, b_chk)
        return ev if board.turn == chess.WHITE else -ev

    moves = sorted(board.legal_moves, key=lambda m: _move_order_score(board, m, rules), reverse=True)
    best = -MATE_SCORE - 1
    for mv in moves:
        mover = board.turn
        board.push(mv)
        nw, nb = w_chk, b_chk
        if rules.get("three_check") and board.is_check():
            if mover == chess.WHITE:
                nw += 1
            else:
                nb += 1
        sc = -_negamax(board, depth - 1, -beta, -alpha, ply + 1, deadline, rules, nw, nb)
        board.pop()
        if sc > best:
            best = sc
        if best > alpha:
            alpha = best
        if alpha >= beta:
            break
    return best


def _choose_ai_move(board: chess.Board, difficulty: str, rules: dict) -> chess.Move | None:
    legal = list(board.legal_moves)
    if not legal:
        return None
    if difficulty == "Easy":
        captures = [m for m in legal if board.is_capture(m)]
        if captures and random.random() < 0.45:
            return random.choice(captures)
        return random.choice(legal)

    w_chk, b_chk = _count_checks_given(board)
    target_depth = 2 if difficulty == "Medium" else 3
    deadline = time.monotonic() + (1.0 if difficulty == "Medium" else 1.5)
    best_move = legal[0]

    for depth in range(1, target_depth + 1):
        try:
            moves = sorted(legal, key=lambda m: _move_order_score(board, m, rules), reverse=True)
            iter_best = moves[0]
            iter_score = -MATE_SCORE - 10
            alpha, beta = -MATE_SCORE - 10, MATE_SCORE + 10
            for mv in moves:
                mover = board.turn
                board.push(mv)
                nw, nb = w_chk, b_chk
                if rules.get("three_check") and board.is_check():
                    if mover == chess.WHITE:
                        nw += 1
                    else:
                        nb += 1
                sc = -_negamax(board, depth - 1, -beta, -alpha, 1, deadline, rules, nw, nb)
                board.pop()
                if sc > iter_score:
                    iter_score, iter_best = sc, mv
                if sc > alpha:
                    alpha = sc
            best_move = iter_best
        except _SearchTimeout:
            break
    return best_move


def _render_board_img(board: chess.Board, orientation: bool, rules: dict) -> None:
    last_mv = board.move_stack[-1] if board.move_stack else None
    check_sq = board.king(board.turn) if board.is_check() else None
    fill_map = {sq: "#22C55E44" for sq in KOTH_SQUARES} if rules.get("koth") else {}
    svg = chess.svg.board(
        board=board,
        size=440,
        lastmove=last_mv,
        check=check_sq,
        fill=fill_map,
        orientation=orientation,
        colors={
            "square light": "#CBD5E1",
            "square dark": "#475569",
            "square light lastmove": "#EAB308",
            "square dark lastmove": "#B45309",
            "margin": "#161B22",
            "coord": "#E6EDF3",
        },
    )
    b64 = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    st.markdown(
        f'<div style="display:flex;justify-content:center;">'
        f'<img src="data:image/svg+xml;base64,{b64}" '
        f'style="max-width:440px;width:100%;border-radius:10px;border:1px solid rgba(212,175,55,0.35);" alt="Chessboard"></div>',
        unsafe_allow_html=True,
    )


def _build_pgn(board: chess.Board, white_name: str, black_name: str, result_code: str, rules: dict) -> str:
    game = chess.pgn.Game()
    game.headers["Event"] = "Strategy Games Arcade"
    game.headers["Date"] = today_iso().replace("-", ".")
    game.headers["White"] = white_name
    game.headers["Black"] = black_name
    game.headers["Result"] = result_code
    variants = _active_rules_list(rules)
    game.headers["Variant"] = ", ".join(variants) if variants else "Standard"
    if board.chess960:
        game.headers["SetUp"] = "1"
        game.headers["FEN"] = board.root().fen()
    node = game
    for mv in board.move_stack:
        node = node.add_variation(mv)
    return str(game)


def _init_chess_state() -> None:
    if "ch_board" not in st.session_state or "ch_rules" not in st.session_state:
        st.session_state.ch_board = chess.Board()
        st.session_state.ch_color = chess.WHITE
        st.session_state.ch_diff = "Medium"
        st.session_state.ch_rules = {"chess960": False, "koth": False, "three_check": False, "no_castling": False}
        st.session_state.ch_result = None
        st.session_state.ch_reason = ""
        st.session_state.ch_pgn_res = "*"
        st.session_state.ch_saved = False
        st.session_state.ch_show_save = False


def _start_new_game(color: bool, diff: str, rules: dict) -> None:
    if rules.get("chess960"):
        pos = random.choice([i for i in range(960) if i != 518])
        b = chess.Board.from_chess960_pos(pos)
    else:
        b = chess.Board()
    if rules.get("no_castling"):
        b.set_castling_fen("-")

    st.session_state.ch_board = b
    st.session_state.ch_color = color
    st.session_state.ch_diff = diff
    st.session_state.ch_rules = dict(rules)
    st.session_state.ch_result = None
    st.session_state.ch_reason = ""
    st.session_state.ch_pgn_res = "*"
    st.session_state.ch_saved = False
    st.session_state.ch_show_save = False
    if color == chess.BLACK:
        ai_mv = _choose_ai_move(b, diff, rules)
        if ai_mv:
            b.push(ai_mv)
            _check_terminal(b, color, rules)


def _check_terminal(board: chess.Board, player_color: bool, rules: dict) -> None:
    if rules.get("koth"):
        wk, bk = board.king(chess.WHITE), board.king(chess.BLACK)
        winner = chess.WHITE if wk in KOTH_SQUARES else (chess.BLACK if bk in KOTH_SQUARES else None)
        if winner is not None:
            st.session_state.ch_result = "Win" if winner == player_color else "Loss"
            st.session_state.ch_pgn_res = "1-0" if winner == chess.WHITE else "0-1"
            st.session_state.ch_reason = "King of the Hill — king reached the center!"
            return

    if rules.get("three_check"):
        w_chk, b_chk = _count_checks_given(board)
        if w_chk >= 3 or b_chk >= 3:
            winner = chess.WHITE if w_chk >= 3 else chess.BLACK
            st.session_state.ch_result = "Win" if winner == player_color else "Loss"
            st.session_state.ch_pgn_res = "1-0" if winner == chess.WHITE else "0-1"
            st.session_state.ch_reason = "Three-Check — 3rd check delivered!"
            return

    if not board.is_game_over():
        return
    outcome = board.outcome()
    if outcome is None or outcome.winner is None:
        st.session_state.ch_result = "Draw"
        st.session_state.ch_pgn_res = "1/2-1/2"
        st.session_state.ch_reason = outcome.termination.name.replace("_", " ").title() if outcome else "Draw"
    elif outcome.winner == player_color:
        st.session_state.ch_result = "Win"
        st.session_state.ch_pgn_res = "1-0" if player_color == chess.WHITE else "0-1"
        st.session_state.ch_reason = "Checkmate — you win!"
    else:
        st.session_state.ch_result = "Loss"
        st.session_state.ch_pgn_res = "0-1" if player_color == chess.WHITE else "1-0"
        st.session_state.ch_reason = "Checkmate — AI wins."


def render_chess_game() -> None:
    _init_chess_state()
    board: chess.Board = st.session_state.ch_board
    player_color: bool = st.session_state.ch_color
    diff: str = st.session_state.ch_diff
    rules: dict = st.session_state.ch_rules
    player_name = st.session_state.get("arc_user", "Player")

    with st.expander("⚙️ House Rules & Alternate Variants (toggle before starting a new game)", expanded=False):
        r1, r2 = st.columns(2)
        with r1:
            v_960 = st.checkbox("Chess960 (Fischer Random)", value=rules["chess960"], key="ch_r_960")
            v_koth = st.checkbox("King of the Hill (d4/e4/d5/e5)", value=rules["koth"], key="ch_r_koth")
        with r2:
            v_3c = st.checkbox("Three-Check", value=rules["three_check"], key="ch_r_3c")
            v_nc = st.checkbox("No Castling", value=rules["no_castling"], key="ch_r_nc")

    c_top1, c_top2, c_top3 = st.columns([1.2, 1.2, 1.2])
    with c_top1:
        pick_color = st.selectbox("Play As", ["White", "Black"], index=0 if player_color == chess.WHITE else 1, key="ch_cfg_col")
    with c_top2:
        pick_diff = st.selectbox("AI Difficulty", ["Easy", "Medium", "Hard"], index=["Easy", "Medium", "Hard"].index(diff), key="ch_cfg_diff")
    with c_top3:
        st.write("")
        st.write("")
        if st.button("New Game (Apply Rules)", type="primary", use_container_width=True, key="ch_new_btn"):
            _start_new_game(
                chess.WHITE if pick_color == "White" else chess.BLACK,
                pick_diff,
                {"chess960": v_960, "koth": v_koth, "three_check": v_3c, "no_castling": v_nc},
            )
            st.rerun()

    discard_clicked, save_early_clicked = render_action_toolbar("ch", can_discard=(len(board.move_stack) > 0 or bool(st.session_state.ch_result)))
    if discard_clicked:
        _start_new_game(player_color, diff, rules)
        st.toast("Chess game discarded & reset.")
        st.rerun()
    if save_early_clicked:
        st.session_state.ch_show_save = True

    active_variants = _active_rules_list(rules)
    st.caption(f"Active rules: **{', '.join(active_variants) if active_variants else 'Standard'}**")

    col_board, col_side = st.columns([1.3, 1])
    with col_board:
        _render_board_img(board, orientation=player_color, rules=rules)

    with col_side:
        result = st.session_state.ch_result
        w_chk, b_chk = _count_checks_given(board)
        if result:
            msg = f"**{result}** — {st.session_state.ch_reason}"
            if result == "Win":
                st.success(msg)
            elif result == "Loss":
                st.error(msg)
            else:
                st.info(msg)
            st.session_state.ch_show_save = True
        else:
            turn_lbl = "Your turn" if board.turn == player_color else "AI thinking…"
            chk_lbl = " • **CHECK**" if board.is_check() else ""
            st.markdown(f"**Move {board.fullmove_number}** • {turn_lbl}{chk_lbl}")
            st.caption(f"Side: {'White' if player_color == chess.WHITE else 'Black'} • Difficulty: {diff}")

        if rules.get("three_check"):
            st.info(f"Checks given — White: **{w_chk}/3** • Black: **{b_chk}/3**")

        if not result and board.turn == player_color:
            san_map = {board.san(m): m for m in board.legal_moves}
            sorted_sans = sorted(san_map.keys())
            sel_san = st.selectbox("Choose Legal Move", sorted_sans, key=f"ch_mv_sel_{len(board.move_stack)}")
            typed_mv = st.text_input("Or Type SAN / UCI (e.g., Nf3 or e2e4)", key=f"ch_mv_txt_{len(board.move_stack)}")

            if st.button("Play Move", type="primary", use_container_width=True, key="ch_play_btn"):
                chosen_mv = None
                if typed_mv.strip():
                    raw = typed_mv.strip()
                    try:
                        chosen_mv = board.parse_san(raw)
                    except ValueError:
                        try:
                            cand = chess.Move.from_uci(raw.lower())
                            if cand in board.legal_moves:
                                chosen_mv = cand
                        except ValueError:
                            chosen_mv = None
                    if chosen_mv is None:
                        st.error(f"Illegal or unrecognized move: `{raw}`")
                else:
                    chosen_mv = san_map[sel_san]

                if chosen_mv is not None:
                    board.push(chosen_mv)
                    _check_terminal(board, player_color, rules)
                    if not st.session_state.ch_result:
                        ai_mv = _choose_ai_move(board, diff, rules)
                        if ai_mv:
                            board.push(ai_mv)
                            _check_terminal(board, player_color, rules)
                    st.rerun()

        b1, b2, b3 = st.columns(3)
        with b1:
            can_undo = len(board.move_stack) >= 2 or (player_color == chess.WHITE and len(board.move_stack) == 1)
            if st.button("Undo Turn", disabled=not can_undo, use_container_width=True, key="ch_undo"):
                if st.session_state.ch_result:
                    st.session_state.ch_result = None
                    st.session_state.ch_reason = ""
                    st.session_state.ch_pgn_res = "*"
                    st.session_state.ch_saved = False
                    st.session_state.ch_show_save = False
                if board.turn == player_color and len(board.move_stack) >= 2:
                    board.pop()
                    board.pop()
                elif len(board.move_stack) >= 1 and not (player_color == chess.BLACK and len(board.move_stack) == 1):
                    board.pop()
                st.rerun()
        with b2:
            if st.button("Claim Draw", disabled=bool(result) or not board.can_claim_draw(), use_container_width=True, key="ch_claim"):
                st.session_state.ch_result = "Draw"
                st.session_state.ch_pgn_res = "1/2-1/2"
                st.session_state.ch_reason = "Claimed draw (50-move or repetition)"
                st.rerun()
        with b3:
            if st.button("Resign", disabled=bool(result) or len(board.move_stack) == 0, use_container_width=True, key="ch_resign"):
                st.session_state.ch_result = "Loss"
                st.session_state.ch_pgn_res = "0-1" if player_color == chess.WHITE else "1-0"
                st.session_state.ch_reason = "Resigned"
                st.rerun()

        white_name = player_name if player_color == chess.WHITE else f"Arcade AI ({diff})"
        black_name = f"Arcade AI ({diff})" if player_color == chess.WHITE else player_name
        pgn_text = _build_pgn(board, white_name, black_name, st.session_state.ch_pgn_res, rules)

        with st.expander("Move List / PGN", expanded=False):
            st.code(pgn_text, language="text")

    if st.session_state.get("ch_show_save"):
        st.divider()
        if st.session_state.ch_saved:
            st.success("Match saved to `Game_History`.")
        else:
            res_val = st.session_state.ch_result or "Completed"
            moves_str = f"{board.fullmove_number} moves ({st.session_state.ch_pgn_res})"
            with st.form("ch_save_form"):
                st.caption(f"Saving to `Game_History` as **{res_val}** ({moves_str})")
                blunder = st.text_input("Key Blunder (optional)", key="ch_blunder")
                lesson = st.text_input("Lesson / Takeaway (optional)", key="ch_lesson")
                if st.form_submit_button("Save Match to Game_History", type="primary", use_container_width=True):
                    if append_row(
                        "Game_History",
                        {
                            "ID": make_id("GM"),
                            "Date": today_iso(),
                            "Game": "Chess",
                            "Difficulty": diff,
                            "Result": res_val,
                            "Score_Or_Moves": moves_str,
                            "Key_Blunder": blunder.strip(),
                            "Lesson": lesson.strip(),
                            "PGN_Or_Meta": pgn_text,
                        },
                    ):
                        st.session_state.ch_saved = True
                        st.toast("Chess match saved for analysis!")
                        st.rerun()
