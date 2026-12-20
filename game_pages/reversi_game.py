import base64
import math
import random
import time
import streamlit as st

from data_store import append_row, make_id, today_iso

N = 8
EMPTY, HUMAN, AI = 0, 1, 2
COL_LETTERS = "ABCDEFGH"
DIRS = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
WEIGHTS = [
    [100, -25, 10, 5, 5, 10, -25, 100],
    [-25, -40, 1, 1, 1, 1, -40, -25],
    [10, 1, 3, 2, 2, 3, 1, 10],
    [5, 1, 2, 1, 1, 2, 1, 5],
    [5, 1, 2, 1, 1, 2, 1, 5],
    [10, 1, 3, 2, 2, 3, 1, 10],
    [-25, -40, 1, 1, 1, 1, -40, -25],
    [100, -25, 10, 5, 5, 10, -25, 100],
]


def _new_board() -> list[list[int]]:
    b = [[EMPTY] * N for _ in range(N)]
    b[3][3] = AI
    b[4][4] = AI
    b[3][4] = HUMAN
    b[4][3] = HUMAN
    return b


def _copy_board(b: list[list[int]]) -> list[list[int]]:
    return [row[:] for row in b]


def _counts(b: list[list[int]]) -> tuple[int, int]:
    hu = sum(row.count(HUMAN) for row in b)
    ai = sum(row.count(AI) for row in b)
    return hu, ai


def _flips(b: list[list[int]], r: int, c: int, player: int) -> list[tuple[int, int]]:
    if b[r][c] != EMPTY:
        return []
    opp = AI if player == HUMAN else HUMAN
    out = []
    for dr, dc in DIRS:
        nr, nc = r + dr, c + dc
        line = []
        while 0 <= nr < N and 0 <= nc < N and b[nr][nc] == opp:
            line.append((nr, nc))
            nr += dr
            nc += dc
        if line and 0 <= nr < N and 0 <= nc < N and b[nr][nc] == player:
            out.extend(line)
    return out


def _legal_moves(b: list[list[int]], player: int) -> dict[tuple[int, int], list[tuple[int, int]]]:
    res = {}
    for r in range(N):
        for c in range(N):
            fl = _flips(b, r, c, player)
            if fl:
                res[(r, c)] = fl
    return res


def _apply(b: list[list[int]], r: int, c: int, player: int, flips: list[tuple[int, int]]) -> list[list[int]]:
    nb = _copy_board(b)
    nb[r][c] = player
    for fr, fc in flips:
        nb[fr][fc] = player
    return nb


def _coord_label(r: int, c: int) -> str:
    return f"{COL_LETTERS[c]}{r + 1}"


def _evaluate(b: list[list[int]]) -> float:
    pos = 0
    ai_c = hu_c = 0
    for r in range(N):
        for c in range(N):
            v = b[r][c]
            if v == AI:
                pos += WEIGHTS[r][c]
                ai_c += 1
            elif v == HUMAN:
                pos -= WEIGHTS[r][c]
                hu_c += 1
    if ai_c + hu_c >= 56:
        return (ai_c - hu_c) * 10.0 + pos * 0.2
    mob = len(_legal_moves(b, AI)) - len(_legal_moves(b, HUMAN))
    return pos + mob * 6.0


def _minimax(b: list[list[int]], depth: int, alpha: float, beta: float, player: int, deadline: float):
    moves = _legal_moves(b, player)
    if depth == 0 or time.monotonic() > deadline:
        return _evaluate(b), None
    if not moves:
        opp = AI if player == HUMAN else HUMAN
        if not _legal_moves(b, opp):
            hu_c, ai_c = _counts(b)
            return (ai_c - hu_c) * 1000.0, None
        sc, _ = _minimax(b, depth - 1, alpha, beta, opp, deadline)
        return sc, None

    ordered = sorted(moves.items(), key=lambda kv: WEIGHTS[kv[0][0]][kv[0][1]], reverse=(player == AI))
    best = ordered[0][0]
    if player == AI:
        val = -math.inf
        for (r, c), fl in ordered:
            nb = _apply(b, r, c, player, fl)
            sc, _ = _minimax(nb, depth - 1, alpha, beta, HUMAN, deadline)
            if sc > val:
                val, best = sc, (r, c)
            alpha = max(alpha, val)
            if alpha >= beta:
                break
        return val, best
    else:
        val = math.inf
        for (r, c), fl in ordered:
            nb = _apply(b, r, c, player, fl)
            sc, _ = _minimax(nb, depth - 1, alpha, beta, AI, deadline)
            if sc < val:
                val, best = sc, (r, c)
            beta = min(beta, val)
            if alpha >= beta:
                break
        return val, best


def _ai_pick_move(b: list[list[int]], moves: dict[tuple[int, int], list[tuple[int, int]]], diff: str) -> tuple[int, int]:
    if diff == "Easy":
        if random.random() < 0.55:
            return random.choice(list(moves.keys()))
        return max(moves.keys(), key=lambda mv: len(moves[mv]))
    depth = 2 if diff == "Medium" else 4
    _, best = _minimax(b, depth, -math.inf, math.inf, AI, time.monotonic() + 1.2)
    return best if best in moves else list(moves.keys())[0]


def _render_svg_board(b: list[list[int]], legal: set[tuple[int, int]], last_mv) -> None:
    cell = 50
    margin = 26
    size = margin + N * cell + 8
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 {size} {size}">',
        f'<rect x="0" y="0" width="{size}" height="{size}" rx="10" fill="#161B22" stroke="rgba(212,175,55,0.45)" stroke-width="2"/>',
    ]
    for i in range(N):
        cx = margin + i * cell + cell / 2
        cy = margin + i * cell + cell / 2
        parts.append(f'<text x="{cx}" y="{margin - 8}" text-anchor="middle" fill="#E6EDF3" font-size="13" font-family="sans-serif">{COL_LETTERS[i]}</text>')
        parts.append(f'<text x="{margin - 13}" y="{cy + 4}" text-anchor="middle" fill="#E6EDF3" font-size="13" font-family="sans-serif">{i + 1}</text>')

    for r in range(N):
        for c in range(N):
            x = margin + c * cell
            y = margin + r * cell
            sq_fill = "#14532D" if (r + c) % 2 == 0 else "#166534"
            parts.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" fill="{sq_fill}" stroke="#0F172A" stroke-width="1"/>')
            v = b[r][c]
            cx, cy = x + cell / 2, y + cell / 2
            if v == HUMAN:
                stroke = "#D4AF37" if last_mv == (r, c) else "#94A3B8"
                sw = 3 if last_mv == (r, c) else 1.5
                parts.append(f'<circle cx="{cx}" cy="{cy}" r="18" fill="#0B0F19" stroke="{stroke}" stroke-width="{sw}"/>')
            elif v == AI:
                stroke = "#D4AF37" if last_mv == (r, c) else "#64748B"
                sw = 3 if last_mv == (r, c) else 1.5
                parts.append(f'<circle cx="{cx}" cy="{cy}" r="18" fill="#F8FAFC" stroke="{stroke}" stroke-width="{sw}"/>')
            elif (r, c) in legal:
                parts.append(f'<circle cx="{cx}" cy="{cy}" r="5" fill="#D4AF37" fill-opacity="0.82"/>')

    parts.append("</svg>")
    b64 = base64.b64encode("".join(parts).encode("utf-8")).decode("ascii")
    st.markdown(
        f'<div style="display:flex;justify-content:center;">'
        f'<img src="data:image/svg+xml;base64,{b64}" style="max-width:434px;width:100%;" alt="Reversi Board"></div>',
        unsafe_allow_html=True,
    )


def _init_rv_state() -> None:
    if "rv_board" not in st.session_state:
        st.session_state.rv_board = _new_board()
        st.session_state.rv_diff = "Medium"
        st.session_state.rv_last = None
        st.session_state.rv_log = []
        st.session_state.rv_undo = []  # snapshots of (board, last, log)
        st.session_state.rv_result = None
        st.session_state.rv_note = ""
        st.session_state.rv_saved = False


def _finish_check() -> None:
    b = st.session_state.rv_board
    if not _legal_moves(b, HUMAN) and not _legal_moves(b, AI):
        hu, ai = _counts(b)
        if hu > ai:
            st.session_state.rv_result = "Win"
        elif ai > hu:
            st.session_state.rv_result = "Loss"
        else:
            st.session_state.rv_result = "Draw"


def render_reversi_game() -> None:
    _init_rv_state()
    b = st.session_state.rv_board
    diff = st.session_state.rv_diff
    result = st.session_state.rv_result
    hu_c, ai_c = _counts(b)
    human_moves = _legal_moves(b, HUMAN) if not result else {}

    c1, c2, c3 = st.columns([1.4, 1.0, 1.0])
    with c1:
        pick_diff = st.selectbox("AI Difficulty", ["Easy", "Medium", "Hard"], index=["Easy", "Medium", "Hard"].index(diff), key="rv_cfg_diff")
    with c2:
        st.write("")
        st.write("")
        if st.button("New Game", type="primary", use_container_width=True, key="rv_new"):
            st.session_state.rv_board = _new_board()
            st.session_state.rv_diff = pick_diff
            st.session_state.rv_last = None
            st.session_state.rv_log = []
            st.session_state.rv_undo = []
            st.session_state.rv_result = None
            st.session_state.rv_note = ""
            st.session_state.rv_saved = False
            st.rerun()
    with c3:
        st.write("")
        st.write("")
        if st.button("Undo Turn", disabled=len(st.session_state.rv_undo) == 0, use_container_width=True, key="rv_undo_btn"):
            prev_b, prev_last, prev_log = st.session_state.rv_undo.pop()
            st.session_state.rv_board = prev_b
            st.session_state.rv_last = prev_last
            st.session_state.rv_log = prev_log
            st.session_state.rv_result = None
            st.session_state.rv_note = ""
            st.session_state.rv_saved = False
            st.rerun()

    col_l, col_r = st.columns([1.25, 1])
    with col_l:
        _render_svg_board(b, set(human_moves.keys()), st.session_state.rv_last)

    with col_r:
        st.markdown(f"### Score — ⚫ You: **{hu_c}**  •  ⚪ AI: **{ai_c}**")
        st.caption(f"Difficulty: {diff} • Gold dots show your legal moves.")

        if st.session_state.rv_note:
            st.info(st.session_state.rv_note)

        if result == "Win":
            st.success(f"**You Win** ({hu_c}–{ai_c})!")
        elif result == "Loss":
            st.error(f"**AI Wins** ({hu_c}–{ai_c}).")
        elif result == "Draw":
            st.info(f"**Draw** ({hu_c}–{ai_c}).")
        elif human_moves:
            options = {
                f"{_coord_label(r, c)}  (flips {len(fl)})": (r, c)
                for (r, c), fl in sorted(human_moves.items())
            }
            pick_lbl = st.selectbox("Select Move", list(options.keys()), key=f"rv_mv_{len(st.session_state.rv_log)}")
            if st.button("Place Disc", type="primary", use_container_width=True, key="rv_play"):
                st.session_state.rv_undo.append((_copy_board(b), st.session_state.rv_last, list(st.session_state.rv_log)))
                st.session_state.rv_note = ""

                mr, mc = options[pick_lbl]
                cur_b = _apply(b, mr, mc, HUMAN, human_moves[(mr, mc)])
                cur_log = list(st.session_state.rv_log) + [f"B:{_coord_label(mr, mc)}"]
                cur_last = (mr, mc)

                # Run AI turns (loops automatically if human must pass)
                passes = []
                while True:
                    ai_moves = _legal_moves(cur_b, AI)
                    if not ai_moves:
                        if _legal_moves(cur_b, HUMAN):
                            passes.append("AI had no moves and passed.")
                        break
                    ar, ac = _ai_pick_move(cur_b, ai_moves, diff)
                    cur_b = _apply(cur_b, ar, ac, AI, ai_moves[(ar, ac)])
                    cur_log.append(f"W:{_coord_label(ar, ac)}")
                    cur_last = (ar, ac)
                    if _legal_moves(cur_b, HUMAN):
                        break
                    if _legal_moves(cur_b, AI):
                        passes.append("You had no legal moves and passed.")
                    else:
                        break

                st.session_state.rv_board = cur_b
                st.session_state.rv_last = cur_last
                st.session_state.rv_log = cur_log
                st.session_state.rv_note = " ".join(passes)
                _finish_check()
                st.rerun()

        if st.session_state.rv_log:
            with st.expander("Move Sequence"):
                st.code(" ".join(st.session_state.rv_log), language="text")

        if result:
            st.divider()
            if st.session_state.rv_saved:
                st.success("Match saved to `Game_History`.")
            else:
                with st.form("rv_save_form"):
                    blunder = st.text_input("Key Blunder (optional)", key="rv_blunder")
                    lesson = st.text_input("Lesson / Takeaway (optional)", key="rv_lesson")
                    if st.form_submit_button("Save Match to Game_History", type="primary", use_container_width=True):
                        if append_row(
                            "Game_History",
                            {
                                "ID": make_id("GM"),
                                "Date": today_iso(),
                                "Game": "Reversi",
                                "Difficulty": diff,
                                "Result": result,
                                "Score_Or_Moves": f"{hu_c}-{ai_c}",
                                "Key_Blunder": blunder.strip(),
                                "Lesson": lesson.strip(),
                                "PGN_Or_Meta": " ".join(st.session_state.rv_log),
                            },
                        ):
                            st.session_state.rv_saved = True
                            st.toast("Reversi match saved!")
                            st.rerun()
