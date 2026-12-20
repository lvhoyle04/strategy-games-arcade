import math
import random
import time
import streamlit as st

from data_store import append_row, make_id, today_iso

ROWS, COLS = 6, 7
EMPTY, HUMAN, AI = 0, 1, 2
COL_ORDER = [3, 2, 4, 1, 5, 0, 6]


def _new_board() -> list[list[int]]:
    return [[EMPTY] * COLS for _ in range(ROWS)]


def _valid_cols(board: list[list[int]]) -> list[int]:
    return [c for c in COL_ORDER if board[0][c] == EMPTY]


def _drop(board: list[list[int]], col: int, piece: int) -> int:
    for r in range(ROWS - 1, -1, -1):
        if board[r][col] == EMPTY:
            board[r][col] = piece
            return r
    return -1


def _undo_col(board: list[list[int]], col: int) -> None:
    for r in range(ROWS):
        if board[r][col] != EMPTY:
            board[r][col] = EMPTY
            return


def _find_win(board: list[list[int]], piece: int):
    for r in range(ROWS):
        for c in range(COLS - 3):
            if all(board[r][c + i] == piece for i in range(4)):
                return [(r, c + i) for i in range(4)]
    for r in range(ROWS - 3):
        for c in range(COLS):
            if all(board[r + i][c] == piece for i in range(4)):
                return [(r + i, c) for i in range(4)]
    for r in range(ROWS - 3):
        for c in range(COLS - 3):
            if all(board[r + i][c + i] == piece for i in range(4)):
                return [(r + i, c + i) for i in range(4)]
    for r in range(3, ROWS):
        for c in range(COLS - 3):
            if all(board[r - i][c + i] == piece for i in range(4)):
                return [(r - i, c + i) for i in range(4)]
    return None


def _score_window(w: list[int], piece: int) -> int:
    opp = HUMAN if piece == AI else AI
    pc = w.count(piece)
    oc = w.count(opp)
    ec = w.count(EMPTY)
    if pc == 4:
        return 1000
    if pc == 3 and ec == 1:
        return 12
    if pc == 2 and ec == 2:
        return 4
    if oc == 3 and ec == 1:
        return -15
    return 0


def _evaluate(board: list[list[int]]) -> int:
    score = sum(3 for r in range(ROWS) if board[r][COLS // 2] == AI)
    score -= sum(3 for r in range(ROWS) if board[r][COLS // 2] == HUMAN)
    for r in range(ROWS):
        for c in range(COLS - 3):
            score += _score_window([board[r][c + i] for i in range(4)], AI)
    for r in range(ROWS - 3):
        for c in range(COLS):
            score += _score_window([board[r + i][c] for i in range(4)], AI)
    for r in range(ROWS - 3):
        for c in range(COLS - 3):
            score += _score_window([board[r + i][c + i] for i in range(4)], AI)
    for r in range(3, ROWS):
        for c in range(COLS - 3):
            score += _score_window([board[r - i][c + i] for i in range(4)], AI)
    return score


def _minimax(board, depth: int, alpha: float, beta: float, maximizing: bool, deadline: float):
    if _find_win(board, AI):
        return 100000 + depth, None
    if _find_win(board, HUMAN):
        return -100000 - depth, None
    valid = _valid_cols(board)
    if not valid:
        return 0, None
    if depth == 0 or time.monotonic() > deadline:
        return _evaluate(board), None

    best_col = valid[0]
    if maximizing:
        val = -math.inf
        for col in valid:
            _drop(board, col, AI)
            sc, _ = _minimax(board, depth - 1, alpha, beta, False, deadline)
            _undo_col(board, col)
            if sc > val:
                val, best_col = sc, col
            alpha = max(alpha, val)
            if alpha >= beta:
                break
        return val, best_col
    else:
        val = math.inf
        for col in valid:
            _drop(board, col, HUMAN)
            sc, _ = _minimax(board, depth - 1, alpha, beta, True, deadline)
            _undo_col(board, col)
            if sc < val:
                val, best_col = sc, col
            beta = min(beta, val)
            if alpha >= beta:
                break
        return val, best_col


def _ai_pick_col(board: list[list[int]], diff: str) -> int:
    valid = _valid_cols(board)
    if diff == "Easy":
        # Take immediate win if spotted, otherwise mostly random
        for c in valid:
            _drop(board, c, AI)
            win = _find_win(board, AI) is not None
            _undo_col(board, c)
            if win:
                return c
        if random.random() < 0.7:
            return random.choice(valid)
        _, col = _minimax([r[:] for r in board], 1, -math.inf, math.inf, True, time.monotonic() + 0.5)
        return col if col is not None else random.choice(valid)

    depth = 3 if diff == "Medium" else 5
    _, col = _minimax([r[:] for r in board], depth, -math.inf, math.inf, True, time.monotonic() + 1.2)
    return col if col is not None else valid[0]


def _render_board_html(board: list[list[int]], win_cells: set[tuple[int, int]], last_cell) -> None:
    cells = []
    for r in range(ROWS):
        row_cells = []
        for c in range(COLS):
            v = board[r][c]
            if v == HUMAN:
                bg = "#D4AF37"
            elif v == AI:
                bg = "#EF4444"
            else:
                bg = "#0D1117"
            if (r, c) in win_cells:
                ring = "box-shadow:0 0 0 3px #4ADE80 inset;"
            elif last_cell == (r, c):
                ring = "box-shadow:0 0 0 3px #F8FAFC inset;"
            else:
                ring = "border:1px solid rgba(148,163,184,0.28);"
            row_cells.append(f'<div style="width:52px;height:52px;border-radius:50%;background:{bg};{ring}margin:auto;"></div>')
        cells.append('<div style="display:grid;grid-template-columns:repeat(7,1fr);gap:8px;margin-bottom:8px;">' + "".join(row_cells) + "</div>")

    board_html = (
        '<div style="background:#1E293B;border:2px solid rgba(212,175,55,0.4);border-radius:14px;'
        'padding:14px;max-width:456px;margin:0 auto;">'
        + "".join(cells)
        + "</div>"
    )
    st.markdown(board_html, unsafe_allow_html=True)


def _init_c4_state() -> None:
    if "c4_board" not in st.session_state:
        st.session_state.c4_board = _new_board()
        st.session_state.c4_diff = "Medium"
        st.session_state.c4_history = []  # list of (col, row, piece)
        st.session_state.c4_win_cells = set()
        st.session_state.c4_result = None
        st.session_state.c4_saved = False


def _reset_c4(diff: str, ai_first: bool) -> None:
    b = _new_board()
    hist = []
    if ai_first:
        col = _ai_pick_col(b, diff)
        r = _drop(b, col, AI)
        hist.append((col, r, AI))
    st.session_state.c4_board = b
    st.session_state.c4_diff = diff
    st.session_state.c4_history = hist
    st.session_state.c4_win_cells = set()
    st.session_state.c4_result = None
    st.session_state.c4_saved = False


def render_connect4_game() -> None:
    _init_c4_state()
    board = st.session_state.c4_board
    diff = st.session_state.c4_diff
    result = st.session_state.c4_result
    hist = st.session_state.c4_history
    last_cell = (hist[-1][1], hist[-1][0]) if hist else None

    c1, c2, c3, c4 = st.columns([1.2, 1.2, 1.0, 1.0])
    with c1:
        pick_diff = st.selectbox("AI Difficulty", ["Easy", "Medium", "Hard"], index=["Easy", "Medium", "Hard"].index(diff), key="c4_cfg_diff")
    with c2:
        first_pick = st.selectbox("First Move", ["You (Gold)", "AI (Red)"], key="c4_cfg_first")
    with c3:
        st.write("")
        st.write("")
        if st.button("New Game", type="primary", use_container_width=True, key="c4_new"):
            _reset_c4(pick_diff, first_pick.startswith("AI"))
            st.rerun()
    with c4:
        st.write("")
        st.write("")
        if st.button("Undo Turn", disabled=len(hist) == 0, use_container_width=True, key="c4_undo"):
            # Pop AI reply (if any) and last human move
            if hist and hist[-1][2] == AI and len(hist) >= 2:
                col_a, row_a, _ = hist.pop()
                board[row_a][col_a] = EMPTY
                col_h, row_h, _ = hist.pop()
                board[row_h][col_h] = EMPTY
            elif hist and hist[-1][2] == HUMAN:
                col_h, row_h, _ = hist.pop()
                board[row_h][col_h] = EMPTY
            st.session_state.c4_win_cells = set()
            st.session_state.c4_result = None
            st.session_state.c4_saved = False
            st.rerun()

    st.caption("🟡 **You** vs. 🔴 **Arcade AI** • Highlighted ring shows the latest drop; green rings mark the winning line.")

    if result == "Win":
        st.success(f"Four in a row — **You Win** in {len(hist)} plies!")
    elif result == "Loss":
        st.error(f"Four in a row — **AI Wins** in {len(hist)} plies.")
    elif result == "Draw":
        st.info("Board full — **Draw**.")

    # Column drop buttons aligned over the board
    _, mid, _ = st.columns([1, 2.2, 1])
    with mid:
        btn_cols = st.columns(COLS)
        for col in range(COLS):
            with btn_cols[col]:
                disabled = bool(result) or board[0][col] != EMPTY
                if st.button(f"↓ {col + 1}", key=f"c4_col_{col}", disabled=disabled, use_container_width=True):
                    r = _drop(board, col, HUMAN)
                    if r >= 0:
                        hist.append((col, r, HUMAN))
                        win_line = _find_win(board, HUMAN)
                        if win_line:
                            st.session_state.c4_win_cells = set(win_line)
                            st.session_state.c4_result = "Win"
                        elif not _valid_cols(board):
                            st.session_state.c4_result = "Draw"
                        else:
                            ai_col = _ai_pick_col(board, diff)
                            ar = _drop(board, ai_col, AI)
                            hist.append((ai_col, ar, AI))
                            ai_win = _find_win(board, AI)
                            if ai_win:
                                st.session_state.c4_win_cells = set(ai_win)
                                st.session_state.c4_result = "Loss"
                            elif not _valid_cols(board):
                                st.session_state.c4_result = "Draw"
                    st.rerun()

        _render_board_html(board, st.session_state.c4_win_cells, last_cell)

    if result:
        st.divider()
        if st.session_state.c4_saved:
            st.success("Match saved to `Game_History`.")
        else:
            with st.form("c4_save_form"):
                blunder = st.text_input("Key Blunder (optional)", key="c4_blunder")
                lesson = st.text_input("Lesson / Takeaway (optional)", key="c4_lesson")
                if st.form_submit_button("Save Match to Game_History", type="primary", use_container_width=True):
                    cols_str = " ".join(str(c + 1) for c, _, _ in hist)
                    if append_row(
                        "Game_History",
                        {
                            "ID": make_id("GM"),
                            "Date": today_iso(),
                            "Game": "Connect 4",
                            "Difficulty": diff,
                            "Result": result,
                            "Score_Or_Moves": f"{len(hist)} plies",
                            "Key_Blunder": blunder.strip(),
                            "Lesson": lesson.strip(),
                            "PGN_Or_Meta": f"Columns: {cols_str}",
                        },
                    ):
                        st.session_state.c4_saved = True
                        st.toast("Connect 4 match saved!")
                        st.rerun()
