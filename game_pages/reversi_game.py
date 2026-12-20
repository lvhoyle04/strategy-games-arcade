import base64
import math
import random
import time
import streamlit as st

from data_store import append_row, make_id, today_iso
from ui_kit import render_action_toolbar

EMPTY, HUMAN, AI = 0, 1, 2
COL_LETTERS = "ABCDEFGH"
DIRS = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def _weights(n: int) -> list[list[int]]:
    if n == 6:
        return [
            [100, -20, 10, 10, -20, 100],
            [-20, -35, 2, 2, -35, -20],
            [10, 2, 1, 1, 2, 10],
            [10, 2, 1, 1, 2, 10],
            [-20, -35, 2, 2, -35, -20],
            [100, -20, 10, 10, -20, 100],
        ]
    return [
        [100, -25, 10, 5, 5, 10, -25, 100],
        [-25, -40, 1, 1, 1, 1, -40, -25],
        [10, 1, 3, 2, 2, 3, 1, 10],
        [5, 1, 2, 1, 1, 2, 1, 5],
        [5, 1, 2, 1, 1, 2, 1, 5],
        [10, 1, 3, 2, 2, 3, 1, 10],
        [-25, -40, 1, 1, 1, 1, -40, -25],
        [100, -25, 10, 5, 5, 10, -25, 100],
    ]


def _new_board(rules: dict) -> list[list[int]]:
    n = 6 if rules.get("board_6x6") else 8
    b = [[EMPTY] * n for _ in range(n)]
    mid = n // 2
    b[mid - 1][mid - 1] = AI
    b[mid][mid] = AI
    b[mid - 1][mid] = HUMAN
    b[mid][mid - 1] = HUMAN
    if rules.get("corner_handicap"):
        owner = HUMAN if rules.get("handicap_for", "You") == "You" else AI
        for cr, cc in ((0, 0), (0, n - 1), (n - 1, 0), (n - 1, n - 1)):
            b[cr][cc] = owner
    return b


def _copy_board(b: list[list[int]]) -> list[list[int]]:
    return [row[:] for row in b]


def _counts(b: list[list[int]]) -> tuple[int, int]:
    return sum(row.count(HUMAN) for row in b), sum(row.count(AI) for row in b)


def _flips(b: list[list[int]], r: int, c: int, player: int) -> list[tuple[int, int]]:
    n = len(b)
    if b[r][c] != EMPTY:
        return []
    opp = AI if player == HUMAN else HUMAN
    out = []
    for dr, dc in DIRS:
        nr, nc = r + dr, c + dc
        line = []
        while 0 <= nr < n and 0 <= nc < n and b[nr][nc] == opp:
            line.append((nr, nc))
            nr += dr
            nc += dc
        if line and 0 <= nr < n and 0 <= nc < n and b[nr][nc] == player:
            out.extend(line)
    return out


def _legal_moves(b: list[list[int]], player: int) -> dict[tuple[int, int], list[tuple[int, int]]]:
    n = len(b)
    res = {}
    for r in range(n):
        for c in range(n):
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


def _active_rules_list(rules: dict) -> list[str]:
    out = []
    if rules.get("anti_reversi"):
        out.append("Anti-Reversi (Fewest Discs Wins)")
    if rules.get("board_6x6"):
        out.append("6×6 Quick Board")
    if rules.get("corner_handicap"):
        out.append(f"4-Corner Handicap ({rules.get('handicap_for', 'You')})")
    return out


def _evaluate(b: list[list[int]], rules: dict) -> float:
    n = len(b)
    w = _weights(n)
    pos = 0
    ai_c = hu_c = 0
    for r in range(n):
        for c in range(n):
            v = b[r][c]
            if v == AI:
                pos += w[r][c]
                ai_c += 1
            elif v == HUMAN:
                pos -= w[r][c]
                hu_c += 1
    end_thresh = n * n - 8
    if ai_c + hu_c >= end_thresh:
        val = (ai_c - hu_c) * 10.0 + pos * 0.2
    else:
        mob = len(_legal_moves(b, AI)) - len(_legal_moves(b, HUMAN))
        val = pos + mob * 6.0
    return -val if rules.get("anti_reversi") else val


def _minimax(b: list[list[int]], depth: int, alpha: float, beta: float, player: int, deadline: float, rules: dict):
    n = len(b)
    w = _weights(n)
    anti = bool(rules.get("anti_reversi"))
    moves = _legal_moves(b, player)
    if depth == 0 or time.monotonic() > deadline:
        return _evaluate(b, rules), None
    if not moves:
        opp = AI if player == HUMAN else HUMAN
        if not _legal_moves(b, opp):
            hu_c, ai_c = _counts(b)
            diff = (hu_c - ai_c) if anti else (ai_c - hu_c)
            return diff * 1000.0, None
        sc, _ = _minimax(b, depth - 1, alpha, beta, opp, deadline, rules)
        return sc, None

    ordered = sorted(
        moves.items(),
        key=lambda kv: w[kv[0][0]][kv[0][1]],
        reverse=(player == AI) ^ anti,
    )
    best = ordered[0][0]
    if player == AI:
        val = -math.inf
        for (r, c), fl in ordered:
            nb = _apply(b, r, c, player, fl)
            sc, _ = _minimax(nb, depth - 1, alpha, beta, HUMAN, deadline, rules)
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
            sc, _ = _minimax(nb, depth - 1, alpha, beta, AI, deadline, rules)
            if sc < val:
                val, best = sc, (r, c)
            beta = min(beta, val)
            if alpha >= beta:
                break
        return val, best


def _ai_pick_move(b: list[list[int]], moves: dict[tuple[int, int], list[tuple[int, int]]], diff: str, rules: dict) -> tuple[int, int]:
    if diff == "Easy":
        if random.random() < 0.55:
            return random.choice(list(moves.keys()))
        if rules.get("anti_reversi"):
            return min(moves.keys(), key=lambda mv: len(moves[mv]))
        return max(moves.keys(), key=lambda mv: len(moves[mv]))
    depth = 2 if diff == "Medium" else (5 if rules.get("board_6x6") else 4)
    _, best = _minimax(b, depth, -math.inf, math.inf, AI, time.monotonic() + 1.2, rules)
    return best if best in moves else list(moves.keys())[0]


def _render_svg_board(b: list[list[int]], legal: set[tuple[int, int]], last_mv) -> None:
    n = len(b)
    cell = 56 if n == 6 else 50
    margin = 26
    size = margin + n * cell + 8
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 {size} {size}">',
        f'<rect x="0" y="0" width="{size}" height="{size}" rx="10" fill="#161B22" stroke="rgba(212,175,55,0.45)" stroke-width="2"/>',
    ]
    for i in range(n):
        cx = margin + i * cell + cell / 2
        cy = margin + i * cell + cell / 2
        parts.append(f'<text x="{cx}" y="{margin - 8}" text-anchor="middle" fill="#E6EDF3" font-size="13" font-family="sans-serif">{COL_LETTERS[i]}</text>')
        parts.append(f'<text x="{margin - 13}" y="{cy + 4}" text-anchor="middle" fill="#E6EDF3" font-size="13" font-family="sans-serif">{i + 1}</text>')

    rad = 20 if n == 6 else 18
    for r in range(n):
        for c in range(n):
            x = margin + c * cell
            y = margin + r * cell
            sq_fill = "#14532D" if (r + c) % 2 == 0 else "#166534"
            parts.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" fill="{sq_fill}" stroke="#0F172A" stroke-width="1"/>')
            v = b[r][c]
            cx, cy = x + cell / 2, y + cell / 2
            if v == HUMAN:
                stroke = "#D4AF37" if last_mv == (r, c) else "#94A3B8"
                sw = 3 if last_mv == (r, c) else 1.5
                parts.append(f'<circle cx="{cx}" cy="{cy}" r="{rad}" fill="#0B0F19" stroke="{stroke}" stroke-width="{sw}"/>')
            elif v == AI:
                stroke = "#D4AF37" if last_mv == (r, c) else "#64748B"
                sw = 3 if last_mv == (r, c) else 1.5
                parts.append(f'<circle cx="{cx}" cy="{cy}" r="{rad}" fill="#F8FAFC" stroke="{stroke}" stroke-width="{sw}"/>')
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
    if "rv_board" not in st.session_state or "rv_rules" not in st.session_state:
        st.session_state.rv_rules = {"anti_reversi": False, "board_6x6": False, "corner_handicap": False, "handicap_for": "You"}
        st.session_state.rv_board = _new_board(st.session_state.rv_rules)
        st.session_state.rv_diff = "Medium"
        st.session_state.rv_last = None
        st.session_state.rv_log = []
        st.session_state.rv_undo = []
        st.session_state.rv_result = None
        st.session_state.rv_note = ""
        st.session_state.rv_saved = False
        st.session_state.rv_show_save = False


def _reset_rv(diff: str, rules: dict) -> None:
    st.session_state.rv_rules = dict(rules)
    st.session_state.rv_board = _new_board(rules)
    st.session_state.rv_diff = diff
    st.session_state.rv_last = None
    st.session_state.rv_log = []
    st.session_state.rv_undo = []
    st.session_state.rv_result = None
    st.session_state.rv_note = ""
    st.session_state.rv_saved = False
    st.session_state.rv_show_save = False


def _finish_check() -> None:
    b = st.session_state.rv_board
    if not _legal_moves(b, HUMAN) and not _legal_moves(b, AI):
        hu, ai = _counts(b)
        if hu == ai:
            st.session_state.rv_result = "Draw"
        elif st.session_state.rv_rules.get("anti_reversi"):
            st.session_state.rv_result = "Win" if hu < ai else "Loss"
        else:
            st.session_state.rv_result = "Win" if hu > ai else "Loss"


def render_reversi_game() -> None:
    _init_rv_state()
    b = st.session_state.rv_board
    diff = st.session_state.rv_diff
    rules = st.session_state.rv_rules
    result = st.session_state.rv_result
    hu_c, ai_c = _counts(b)
    human_moves = _legal_moves(b, HUMAN) if not result else {}

    with st.expander("⚙️ House Rules & Alternate Variants (toggle before starting a new game)", expanded=False):
        r1, r2, r3 = st.columns(3)
        with r1:
            v_anti = st.checkbox("Anti-Reversi (Misère)", value=rules["anti_reversi"], key="rv_r_anti")
        with r2:
            v_6x6 = st.checkbox("6×6 Quick Board", value=rules["board_6x6"], key="rv_r_6")
        with r3:
            v_hc = st.checkbox("4-Corner Handicap", value=rules["corner_handicap"], key="rv_r_hc")
            v_hc_for = st.selectbox("Give Corners To", ["You", "AI"], index=0 if rules.get("handicap_for", "You") == "You" else 1, disabled=not v_hc, key="rv_r_hcf")

    c1, c2, c3 = st.columns([1.4, 1.2, 1.0])
    with c1:
        pick_diff = st.selectbox("AI Difficulty", ["Easy", "Medium", "Hard"], index=["Easy", "Medium", "Hard"].index(diff), key="rv_cfg_diff")
    with c2:
        st.write("")
        st.write("")
        if st.button("New Game (Apply Rules)", type="primary", use_container_width=True, key="rv_new"):
            _reset_rv(pick_diff, {"anti_reversi": v_anti, "board_6x6": v_6x6, "corner_handicap": v_hc, "handicap_for": v_hc_for})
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
            st.session_state.rv_show_save = False
            st.rerun()

    discard_clicked, save_early_clicked = render_action_toolbar("rv", can_discard=(len(st.session_state.rv_log) > 0 or bool(result)))
    if discard_clicked:
        _reset_rv(diff, rules)
        st.toast("Reversi game discarded & reset.")
        st.rerun()
    if save_early_clicked:
        st.session_state.rv_show_save = True

    active_variants = _active_rules_list(rules)
    col_l, col_r = st.columns([1.25, 1])
    with col_l:
        _render_svg_board(b, set(human_moves.keys()), st.session_state.rv_last)

    with col_r:
        goal_note = "Fewest discs wins!" if rules.get("anti_reversi") else "Most discs wins."
        st.markdown(f"### Score — ⚫ You: **{hu_c}**  •  ⚪ AI: **{ai_c}**")
        st.caption(f"{goal_note} • Difficulty: {diff} • Active rules: **{', '.join(active_variants) if active_variants else 'Standard'}**")

        if st.session_state.rv_note:
            st.info(st.session_state.rv_note)

        if result == "Win":
            st.success(f"**You Win** ({hu_c}–{ai_c})!")
            st.session_state.rv_show_save = True
        elif result == "Loss":
            st.error(f"**AI Wins** ({hu_c}–{ai_c}).")
            st.session_state.rv_show_save = True
        elif result == "Draw":
            st.info(f"**Draw** ({hu_c}–{ai_c}).")
            st.session_state.rv_show_save = True
        elif human_moves:
            options = {f"{_coord_label(r, c)}  (flips {len(fl)})": (r, c) for (r, c), fl in sorted(human_moves.items())}
            pick_lbl = st.selectbox("Select Move", list(options.keys()), key=f"rv_mv_{len(st.session_state.rv_log)}")
            if st.button("Place Disc", type="primary", use_container_width=True, key="rv_play"):
                st.session_state.rv_undo.append((_copy_board(b), st.session_state.rv_last, list(st.session_state.rv_log)))
                st.session_state.rv_note = ""

                mr, mc = options[pick_lbl]
                cur_b = _apply(b, mr, mc, HUMAN, human_moves[(mr, mc)])
                cur_log = list(st.session_state.rv_log) + [f"B:{_coord_label(mr, mc)}"]
                cur_last = (mr, mc)

                passes = []
                while True:
                    ai_moves = _legal_moves(cur_b, AI)
                    if not ai_moves:
                        if _legal_moves(cur_b, HUMAN):
                            passes.append("AI had no moves and passed.")
                        break
                    ar, ac = _ai_pick_move(cur_b, ai_moves, diff, rules)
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

    if st.session_state.get("rv_show_save"):
        st.divider()
        if st.session_state.rv_saved:
            st.success("Match saved to `Game_History`.")
        else:
            res_val = result or "Completed"
            with st.form("rv_save_form"):
                st.caption(f"Saving to `Game_History` as **{res_val}** ({hu_c}-{ai_c})")
                blunder = st.text_input("Key Blunder (optional)", key="rv_blunder")
                lesson = st.text_input("Lesson / Takeaway (optional)", key="rv_lesson")
                if st.form_submit_button("Save Match to Game_History", type="primary", use_container_width=True):
                    rules_meta = ", ".join(active_variants) if active_variants else "Standard"
                    if append_row(
                        "Game_History",
                        {
                            "ID": make_id("GM"),
                            "Date": today_iso(),
                            "Game": "Reversi",
                            "Difficulty": diff,
                            "Result": res_val,
                            "Score_Or_Moves": f"{hu_c}-{ai_c}",
                            "Key_Blunder": blunder.strip(),
                            "Lesson": lesson.strip(),
                            "PGN_Or_Meta": f"Rules: {rules_meta} | Moves: {' '.join(st.session_state.rv_log)}",
                        },
                    ):
                        st.session_state.rv_saved = True
                        st.toast("Reversi match saved for analysis!")
                        st.rerun()
