import math
import random
import time
import streamlit as st

from data_store import append_row, make_id, today_iso
from ui_kit import render_action_toolbar

EMPTY, HUMAN, AI = 0, 1, 2


def _board_dims(rules: dict) -> tuple[int, int, int]:
    if rules.get("five_in_row"):
        return 7, 8, 5
    return 6, 7, 4


def _col_order(cols: int) -> list[int]:
    center = cols // 2
    return sorted(range(cols), key=lambda c: abs(c - center))


def _new_board(rows: int, cols: int) -> list[list[int]]:
    return [[EMPTY] * cols for _ in range(rows)]


def _copy_board(board: list[list[int]]) -> list[list[int]]:
    return [row[:] for row in board]


def _valid_drops(board: list[list[int]]) -> list[int]:
    return [c for c in _col_order(len(board[0])) if board[0][c] == EMPTY]


def _valid_pops(board: list[list[int]], piece: int, rules: dict) -> list[int]:
    if not rules.get("popout"):
        return []
    rows, cols = len(board), len(board[0])
    return [c for c in range(cols) if board[rows - 1][c] == piece]


def _drop(board: list[list[int]], col: int, piece: int) -> int:
    for r in range(len(board) - 1, -1, -1):
        if board[r][col] == EMPTY:
            board[r][col] = piece
            return r
    return -1


def _pop(board: list[list[int]], col: int, piece: int) -> bool:
    rows = len(board)
    if board[rows - 1][col] != piece:
        return False
    for r in range(rows - 1, 0, -1):
        board[r][col] = board[r - 1][col]
    board[0][col] = EMPTY
    return True


def _find_win(board: list[list[int]], piece: int, connect_n: int, wrap: bool):
    rows, cols = len(board), len(board[0])
    dirs = [(0, 1), (1, 0), (1, 1), (-1, 1)]
    for r in range(rows):
        for c in range(cols):
            if board[r][c] != piece:
                continue
            for dr, dc in dirs:
                cells = []
                seen = set()
                for k in range(connect_n):
                    nr = r + dr * k
                    nc = (c + dc * k) % cols if wrap else c + dc * k
                    if 0 <= nr < rows and 0 <= nc < cols and (nr, nc) not in seen and board[nr][nc] == piece:
                        cells.append((nr, nc))
                        seen.add((nr, nc))
                    else:
                        break
                if len(cells) == connect_n:
                    return cells
    return None


def _score_window(w: list[int], piece: int, connect_n: int) -> int:
    opp = HUMAN if piece == AI else AI
    pc = w.count(piece)
    oc = w.count(opp)
    ec = w.count(EMPTY)
    if pc == connect_n:
        return 1000
    if pc == connect_n - 1 and ec == 1:
        return 14
    if pc == connect_n - 2 and ec == 2:
        return 4
    if oc == connect_n - 1 and ec == 1:
        return -18
    return 0


def _evaluate(board: list[list[int]], connect_n: int, wrap: bool) -> int:
    rows, cols = len(board), len(board[0])
    mid = cols // 2
    score = sum(3 for r in range(rows) if board[r][mid] == AI) - sum(3 for r in range(rows) if board[r][mid] == HUMAN)
    dirs = [(0, 1), (1, 0), (1, 1), (-1, 1)]
    for r in range(rows):
        for c in range(cols):
            for dr, dc in dirs:
                end_r = r + dr * (connect_n - 1)
                end_c = c + dc * (connect_n - 1)
                if not (0 <= end_r < rows):
                    continue
                if not wrap and not (0 <= end_c < cols):
                    continue
                window = [board[r + dr * k][(c + dc * k) % cols if wrap else c + dc * k] for k in range(connect_n)]
                score += _score_window(window, AI, connect_n)
    return score


def _apply_action(board: list[list[int]], action: tuple[str, int], piece: int) -> list[list[int]]:
    nb = _copy_board(board)
    kind, col = action
    if kind == "D":
        _drop(nb, col, piece)
    else:
        _pop(nb, col, piece)
    return nb


def _minimax(board: list[list[int]], depth: int, alpha: float, beta: float, maximizing: bool, deadline: float, rules: dict, connect_n: int):
    wrap = bool(rules.get("wrap_around"))
    if _find_win(board, AI, connect_n, wrap):
        return 100000 + depth, None
    if _find_win(board, HUMAN, connect_n, wrap):
        return -100000 - depth, None

    piece = AI if maximizing else HUMAN
    actions = [("D", c) for c in _valid_drops(board)] + [("P", c) for c in _valid_pops(board, piece, rules)]
    if not actions:
        return 0, None
    if depth == 0 or time.monotonic() > deadline:
        return _evaluate(board, connect_n, wrap), None

    best_act = actions[0]
    if maximizing:
        val = -math.inf
        for act in actions:
            nb = _apply_action(board, act, AI)
            if _find_win(nb, AI, connect_n, wrap):
                sc = 100000 + depth
            else:
                sc, _ = _minimax(nb, depth - 1, alpha, beta, False, deadline, rules, connect_n)
            if sc > val:
                val, best_act = sc, act
            alpha = max(alpha, val)
            if alpha >= beta:
                break
        return val, best_act
    else:
        val = math.inf
        for act in actions:
            nb = _apply_action(board, act, HUMAN)
            if _find_win(nb, HUMAN, connect_n, wrap):
                sc = -100000 - depth
            else:
                sc, _ = _minimax(nb, depth - 1, alpha, beta, True, deadline, rules, connect_n)
            if sc < val:
                val, best_act = sc, act
            beta = min(beta, val)
            if alpha >= beta:
                break
        return val, best_act


def _ai_pick_action(board: list[list[int]], diff: str, rules: dict) -> tuple[str, int]:
    _, _, connect_n = _board_dims(rules)
    wrap = bool(rules.get("wrap_around"))
    actions = [("D", c) for c in _valid_drops(board)] + [("P", c) for c in _valid_pops(board, AI, rules)]

    if diff == "Easy":
        for act in actions:
            nb = _apply_action(board, act, AI)
            if _find_win(nb, AI, connect_n, wrap):
                return act
        return random.choice(actions)

    heavy = bool(rules.get("five_in_row") or rules.get("popout"))
    depth = 3 if diff == "Medium" else (4 if heavy else 5)
    _, act = _minimax(board, depth, -math.inf, math.inf, True, time.monotonic() + 1.1, rules, connect_n)
    return act if act in actions else actions[0]


def _active_rules_list(rules: dict) -> list[str]:
    out = []
    if rules.get("five_in_row"):
        out.append("5-in-a-Row (8×7)")
    if rules.get("wrap_around"):
        out.append("Wrap-Around Columns")
    if rules.get("popout"):
        out.append("PopOut")
    return out


def _render_board_html(board: list[list[int]], win_cells: set[tuple[int, int]], last_cell) -> None:
    rows, cols = len(board), len(board[0])
    disc_px = 46 if cols >= 8 else 52
    max_w = 490 if cols >= 8 else 456
    row_htmls = []
    for r in range(rows):
        cells = []
        for c in range(cols):
            v = board[r][c]
            bg = "#D4AF37" if v == HUMAN else ("#EF4444" if v == AI else "#0D1117")
            if (r, c) in win_cells:
                ring = "box-shadow:0 0 0 3px #4ADE80 inset;"
            elif last_cell == (r, c):
                ring = "box-shadow:0 0 0 3px #F8FAFC inset;"
            else:
                ring = "border:1px solid rgba(148,163,184,0.28);"
            cells.append(f'<div style="width:{disc_px}px;height:{disc_px}px;border-radius:50%;background:{bg};{ring}margin:auto;"></div>')
        row_htmls.append(f'<div style="display:grid;grid-template-columns:repeat({cols},1fr);gap:8px;margin-bottom:8px;">{"".join(cells)}</div>')

    st.markdown(
        f'<div style="background:#1E293B;border:2px solid rgba(212,175,55,0.4);border-radius:14px;'
        f'padding:14px;max-width:{max_w}px;margin:0 auto;">{"".join(row_htmls)}</div>',
        unsafe_allow_html=True,
    )


def _init_c4_state() -> None:
    if "c4_board" not in st.session_state or "c4_rules" not in st.session_state:
        st.session_state.c4_rules = {"five_in_row": False, "wrap_around": False, "popout": False}
        st.session_state.c4_board = _new_board(6, 7)
        st.session_state.c4_diff = "Medium"
        st.session_state.c4_history = []
        st.session_state.c4_last_cell = None
        st.session_state.c4_win_cells = set()
        st.session_state.c4_result = None
        st.session_state.c4_saved = False
        st.session_state.c4_show_save = False


def _reset_c4(diff: str, ai_first: bool, rules: dict) -> None:
    rows, cols, _ = _board_dims(rules)
    b = _new_board(rows, cols)
    hist = []
    last_cell = None
    if ai_first:
        snap = _copy_board(b)
        act = _ai_pick_action(b, diff, rules)
        r = _drop(b, act[1], AI)
        hist.append((snap, f"D{act[1] + 1}", AI))
        last_cell = (r, act[1])
    st.session_state.c4_rules = dict(rules)
    st.session_state.c4_board = b
    st.session_state.c4_diff = diff
    st.session_state.c4_history = hist
    st.session_state.c4_last_cell = last_cell
    st.session_state.c4_win_cells = set()
    st.session_state.c4_result = None
    st.session_state.c4_saved = False
    st.session_state.c4_show_save = False


def _execute_human_turn(kind: str, col: int) -> None:
    rules = st.session_state.c4_rules
    board = st.session_state.c4_board
    diff = st.session_state.c4_diff
    _, _, connect_n = _board_dims(rules)
    wrap = bool(rules.get("wrap_around"))

    snap_h = _copy_board(board)
    if kind == "D":
        r = _drop(board, col, HUMAN)
        if r < 0:
            return
        st.session_state.c4_last_cell = (r, col)
    else:
        if not _pop(board, col, HUMAN):
            return
        st.session_state.c4_last_cell = (len(board) - 1, col)
    st.session_state.c4_history.append((snap_h, f"{kind}{col + 1}", HUMAN))

    hu_win = _find_win(board, HUMAN, connect_n, wrap)
    ai_win_after_pop = _find_win(board, AI, connect_n, wrap) if kind == "P" else None
    if hu_win:
        st.session_state.c4_win_cells = set(hu_win)
        st.session_state.c4_result = "Win"
        return
    if ai_win_after_pop:
        st.session_state.c4_win_cells = set(ai_win_after_pop)
        st.session_state.c4_result = "Loss"
        return
    if not _valid_drops(board) and not _valid_pops(board, AI, rules):
        st.session_state.c4_result = "Draw"
        return

    snap_a = _copy_board(board)
    ai_kind, ai_col = _ai_pick_action(board, diff, rules)
    if ai_kind == "D":
        ar = _drop(board, ai_col, AI)
        st.session_state.c4_last_cell = (ar, ai_col)
    else:
        _pop(board, ai_col, AI)
        st.session_state.c4_last_cell = (len(board) - 1, ai_col)
    st.session_state.c4_history.append((snap_a, f"{ai_kind}{ai_col + 1}", AI))

    ai_win = _find_win(board, AI, connect_n, wrap)
    hu_win_after_pop = _find_win(board, HUMAN, connect_n, wrap) if ai_kind == "P" else None
    if ai_win:
        st.session_state.c4_win_cells = set(ai_win)
        st.session_state.c4_result = "Loss"
    elif hu_win_after_pop:
        st.session_state.c4_win_cells = set(hu_win_after_pop)
        st.session_state.c4_result = "Win"
    elif not _valid_drops(board) and not _valid_pops(board, HUMAN, rules):
        st.session_state.c4_result = "Draw"


def render_connect4_game() -> None:
    _init_c4_state()
    board = st.session_state.c4_board
    diff = st.session_state.c4_diff
    rules = st.session_state.c4_rules
    result = st.session_state.c4_result
    hist = st.session_state.c4_history
    rows, cols, connect_n = _board_dims(rules)

    with st.expander("⚙️ House Rules & Alternate Variants (toggle before starting a new game)", expanded=False):
        r1, r2, r3 = st.columns(3)
        with r1:
            v_5 = st.checkbox("5-in-a-Row (8×7 Grid)", value=rules["five_in_row"], key="c4_r_5")
        with r2:
            v_wrap = st.checkbox("Wrap-Around Columns", value=rules["wrap_around"], key="c4_r_wrap")
        with r3:
            v_pop = st.checkbox("PopOut (Pop Bottom Disc)", value=rules["popout"], key="c4_r_pop")

    c1, c2, c3, c4 = st.columns([1.2, 1.2, 1.2, 1.0])
    with c1:
        pick_diff = st.selectbox("AI Difficulty", ["Easy", "Medium", "Hard"], index=["Easy", "Medium", "Hard"].index(diff), key="c4_cfg_diff")
    with c2:
        first_pick = st.selectbox("First Move", ["You (Gold)", "AI (Red)"], key="c4_cfg_first")
    with c3:
        st.write("")
        st.write("")
        if st.button("New Game (Apply Rules)", type="primary", use_container_width=True, key="c4_new"):
            _reset_c4(pick_diff, first_pick.startswith("AI"), {"five_in_row": v_5, "wrap_around": v_wrap, "popout": v_pop})
            st.rerun()
    with c4:
        st.write("")
        st.write("")
        if st.button("Undo Turn", disabled=len(hist) == 0, use_container_width=True, key="c4_undo"):
            if hist and hist[-1][2] == AI and len(hist) >= 2:
                hist.pop()
                snap, _, _ = hist.pop()
                st.session_state.c4_board = snap
            elif hist:
                snap, _, _ = hist.pop()
                st.session_state.c4_board = snap
            st.session_state.c4_last_cell = None
            st.session_state.c4_win_cells = set()
            st.session_state.c4_result = None
            st.session_state.c4_saved = False
            st.session_state.c4_show_save = False
            st.rerun()

    discard_clicked, save_early_clicked = render_action_toolbar("c4", can_discard=(len(hist) > 0 or bool(result)))
    if discard_clicked:
        _reset_c4(diff, False, rules)
        st.toast("Connect 4 game discarded & reset.")
        st.rerun()
    if save_early_clicked:
        st.session_state.c4_show_save = True

    active_variants = _active_rules_list(rules)
    st.caption(
        f"🟡 **You** vs. 🔴 **Arcade AI** • Connect **{connect_n}** • "
        f"Active rules: **{', '.join(active_variants) if active_variants else 'Standard'}**"
    )

    if result == "Win":
        st.success(f"{connect_n} in a row — **You Win** in {len(hist)} plies!")
        st.session_state.c4_show_save = True
    elif result == "Loss":
        st.error(f"{connect_n} in a row — **AI Wins** in {len(hist)} plies.")
        st.session_state.c4_show_save = True
    elif result == "Draw":
        st.info("No legal moves remaining — **Draw**.")
        st.session_state.c4_show_save = True

    _, mid, _ = st.columns([0.8, 2.6, 0.8])
    with mid:
        drop_cols = st.columns(cols)
        for col in range(cols):
            with drop_cols[col]:
                if st.button(f"↓ {col + 1}", key=f"c4_drop_{col}", disabled=bool(result) or board[0][col] != EMPTY, use_container_width=True):
                    _execute_human_turn("D", col)
                    st.rerun()

        _render_board_html(board, st.session_state.c4_win_cells, st.session_state.c4_last_cell)

        if rules.get("popout"):
            st.caption("PopOut — remove your own gold disc from the bottom row:")
            pop_cols = st.columns(cols)
            for col in range(cols):
                with pop_cols[col]:
                    can_pop = (not result) and board[rows - 1][col] == HUMAN
                    if st.button(f"↑ {col + 1}", key=f"c4_pop_{col}", disabled=not can_pop, use_container_width=True):
                        _execute_human_turn("P", col)
                        st.rerun()

    if st.session_state.get("c4_show_save"):
        st.divider()
        if st.session_state.c4_saved:
            st.success("Match saved to `Game_History`.")
        else:
            res_val = result or "Completed"
            with st.form("c4_save_form"):
                st.caption(f"Saving to `Game_History` as **{res_val}** ({len(hist)} plies)")
                blunder = st.text_input("Key Blunder (optional)", key="c4_blunder")
                lesson = st.text_input("Lesson / Takeaway (optional)", key="c4_lesson")
                if st.form_submit_button("Save Match to Game_History", type="primary", use_container_width=True):
                    moves_str = " ".join(lbl for _, lbl, _ in hist)
                    rules_meta = ", ".join(active_variants) if active_variants else "Standard"
                    if append_row(
                        "Game_History",
                        {
                            "ID": make_id("GM"),
                            "Date": today_iso(),
                            "Game": "Connect 4",
                            "Difficulty": diff,
                            "Result": res_val,
                            "Score_Or_Moves": f"{len(hist)} plies",
                            "Key_Blunder": blunder.strip(),
                            "Lesson": lesson.strip(),
                            "PGN_Or_Meta": f"Rules: {rules_meta} | Moves: {moves_str}",
                        },
                    ):
                        st.session_state.c4_saved = True
                        st.toast("Connect 4 match saved for analysis!")
                        st.rerun()
