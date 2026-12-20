import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from data_store import (
    append_row,
    clear_sheet_cache,
    delete_row_by_id,
    load_sheet_cached,
    make_id,
    today_iso,
    update_row_by_id,
)
from ui_kit import kpi_card


TABLETOP_PRESETS = [
    "Dominion",
    "Catan: Seafarers",
    "BANG!",
    "Wits & Wagers Family",
    "Texas Hold'em",
    "Chess (OTB)",
    "Connect 4",
    "Reversi",
    "Other (type below)",
]

RESULT_CHOICES = ["Win", "Loss", "Draw", "Completed"]


def _clean_str(val) -> str:
    if val is None or pd.isna(val):
        return ""
    s = str(val).strip()
    return "" if s.lower() == "nan" else s


def _current_win_streak(df: pd.DataFrame) -> int:
    if df.empty:
        return 0
    tmp = df.copy()
    tmp["_dt"] = pd.to_datetime(tmp["Date"], errors="coerce")
    tmp = tmp.sort_values("_dt", ascending=False)
    streak = 0
    for r in tmp["Result"].apply(_clean_str):
        rl = r.lower()
        if rl == "win":
            streak += 1
        elif rl in {"loss", "draw"}:
            break
    return streak


def _render_breakdown_chart(df: pd.DataFrame) -> None:
    if df.empty:
        st.info("Play a match in Chess, Connect 4, or Reversi—or log a tabletop session—to build your stats chart.")
        return

    tmp = df.copy()
    tmp["_game"] = tmp["Game"].apply(lambda v: _clean_str(v) or "Unknown")
    tmp["_res"] = tmp["Result"].apply(lambda v: _clean_str(v).title() or "Completed")

    grouped = tmp.groupby(["_game", "_res"], as_index=False).size()
    games = sorted(grouped["_game"].unique())
    colors = {
        "Win": "#4ADE80",
        "Loss": "#F87171",
        "Draw": "#FBBF24",
        "Completed": "#60A5FA",
    }

    fig = go.Figure()
    for res_name in ["Win", "Loss", "Draw", "Completed"]:
        sub = grouped[grouped["_res"] == res_name]
        if sub.empty:
            continue
        counts_map = dict(zip(sub["_game"], sub["size"]))
        fig.add_trace(
            go.Bar(
                x=games,
                y=[counts_map.get(g, 0) for g in games],
                name=res_name,
                marker_color=colors.get(res_name, "#94A3B8"),
            )
        )

    fig.update_layout(
        barmode="stack",
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(22, 27, 34, 0.72)",
        margin=dict(l=10, r=10, t=26, b=10),
        height=270,
        yaxis_title="Sessions",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        font=dict(color="#C9D1D9"),
    )
    st.plotly_chart(fig, use_container_width=True)


def render_lobby() -> None:
    h_l, h_r = st.columns([4, 1])
    with h_l:
        st.subheader("Arcade Lobby & Session History")
        st.caption("Tracks every bot match and logged tabletop night in `Game_History`.")
    with h_r:
        if st.button("Refresh", key="arc_lob_refresh", use_container_width=True):
            clear_sheet_cache()
            st.rerun()

    apps_cfg = st.secrets.get("apps", {})
    poker_url = _clean_str(apps_cfg.get("poker_url", ""))
    hub_url = _clean_str(apps_cfg.get("hub_url", ""))

    df = load_sheet_cached("Game_History")
    total_sessions = len(df)
    wins = losses = draws = 0
    unique_games = 0

    if not df.empty:
        res_low = df["Result"].apply(lambda v: _clean_str(v).lower())
        wins = int((res_low == "win").sum())
        losses = int((res_low == "loss").sum())
        draws = int((res_low == "draw").sum())
        unique_games = df["Game"].apply(_clean_str).replace("", pd.NA).dropna().nunique()

    decided = wins + losses + draws
    win_rate_str = f"{(wins / decided) * 100:.0f}%" if decided > 0 else "—"
    streak = _current_win_streak(df)

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        kpi_card("Total Sessions", str(total_sessions), f"{unique_games} distinct game(s)", gold=True)
    with k2:
        kpi_card("Win Rate", win_rate_str, f"{wins}W • {losses}L • {draws}D", gold=False)
    with k3:
        kpi_card("Win Streak", str(streak), "Latest decided results", gold=True)
    with k4:
        kpi_card("Arcade Roster", "3 + Poker", "Chess • Connect 4 • Reversi", gold=False)

    t_over, t_log, t_hist = st.tabs(["Overview & Links", "Log Tabletop / External Game", "History & Reflections"])

    with t_over:
        cl, cr = st.columns([1.4, 1])
        with cl:
            st.markdown("#### Results by Game")
            _render_breakdown_chart(df)
        with cr:
            st.markdown("#### Quick Launch")
            st.caption("Use the top bar for Chess, Connect 4, and Reversi, or jump to your connected apps:")
            if poker_url:
                st.link_button("Open Poker League App", poker_url, use_container_width=True)
            else:
                st.button("Poker League App (add poker_url in secrets)", disabled=True, use_container_width=True)
            if hub_url:
                st.link_button("Open Daily Hub & Formation", hub_url, use_container_width=True)
            else:
                st.button("Daily Hub (add hub_url in secrets)", disabled=True, use_container_width=True)

            st.markdown("##### Latest Lessons")
            if df.empty:
                st.caption("Add lessons after games to review recurring patterns here.")
            else:
                lessons = df[df["Lesson"].apply(_clean_str) != ""].tail(4).iloc[::-1]
                if lessons.empty:
                    st.caption("No lessons recorded yet.")
                else:
                    for _, r in lessons.iterrows():
                        st.markdown(f"**{_clean_str(r.get('Game', ''))}** ({_clean_str(r.get('Date', ''))}): {_clean_str(r.get('Lesson', ''))}")

    with t_log:
        st.markdown("#### Log a Tabletop or External Session")
        with st.form("arc_manual_form", clear_on_submit=True):
            c1, c2, c3 = st.columns([1.1, 1.5, 1.2])
            with c1:
                g_date = st.date_input("Date", value=pd.to_datetime(today_iso()).date(), key="arc_m_date")
            with c2:
                g_pick = st.selectbox("Game", TABLETOP_PRESETS, key="arc_m_pick")
            with c3:
                g_custom = st.text_input("Custom Game Name (if Other)", key="arc_m_custom")

            c4, c5, c6 = st.columns([1.2, 1.0, 1.4])
            with c4:
                g_diff = st.text_input("Opponent / Setup / Difficulty", placeholder="e.g., 4-player family, Hard AI", key="arc_m_diff")
            with c5:
                g_res = st.selectbox("Result", RESULT_CHOICES, key="arc_m_res")
            with c6:
                g_score = st.text_input("Score / Moves / Place", placeholder="e.g., 1st (42 VP), 34 moves", key="arc_m_score")

            g_blunder = st.text_input("Key Blunder / Turning Point", placeholder="What swung the match?", key="arc_m_blunder")
            g_lesson = st.text_area("Lesson / Takeaway", height=90, key="arc_m_lesson")
            g_meta = st.text_input("Expansions / Meta / PGN (optional)", placeholder="e.g., Cornucopia & Guilds kingdom", key="arc_m_meta")

            if st.form_submit_button("Save Session to Game_History", type="primary", use_container_width=True):
                game_name = g_custom.strip() if g_pick.startswith("Other") else g_pick
                if not game_name:
                    st.warning("Enter a game name before saving.")
                else:
                    gid = make_id("GM")
                    payload = {
                        "ID": gid,
                        "Date": g_date.isoformat(),
                        "Game": game_name,
                        "Difficulty": g_diff.strip(),
                        "Result": g_res,
                        "Score_Or_Moves": g_score.strip(),
                        "Key_Blunder": g_blunder.strip(),
                        "Lesson": g_lesson.strip(),
                        "PGN_Or_Meta": g_meta.strip(),
                    }
                    if append_row("Game_History", payload):
                        st.toast(f"Saved {game_name} ({gid})")
                        st.rerun()

    with t_hist:
        if df.empty:
            st.info("No sessions recorded yet.")
            return

        f1, f2, f3 = st.columns([1.4, 1.0, 1.6])
        games_list = ["All"] + sorted({v for v in df["Game"].apply(_clean_str) if v})
        res_list = ["All"] + sorted({v for v in df["Result"].apply(_clean_str) if v})
        with f1:
            sel_g = st.selectbox("Filter Game", games_list, key="arc_h_g")
        with f2:
            sel_r = st.selectbox("Filter Result", res_list, key="arc_h_r")
        with f3:
            hq = st.text_input("Search notes, blunder, or lesson", key="arc_h_q")

        view = df.copy()
        view["_dt"] = pd.to_datetime(view["Date"], errors="coerce")
        if sel_g != "All":
            view = view[view["Game"].apply(_clean_str) == sel_g]
        if sel_r != "All":
            view = view[view["Result"].apply(_clean_str) == sel_r]
        if hq.strip():
            ql = hq.strip().lower()
            view = view[view.apply(lambda r: ql in " ".join(r.astype(str)).lower(), axis=1)]

        view = view.sort_values("_dt", ascending=False).drop(columns=["_dt"])
        st.caption(f"Showing {len(view)} of {len(df)} session(s)")
        st.dataframe(
            view[["ID", "Date", "Game", "Difficulty", "Result", "Score_Or_Moves", "Key_Blunder", "Lesson"]],
            use_container_width=True,
            hide_index=True,
        )

        with st.expander("Add/Edit Reflection or Delete Session"):
            opts = {}
            for _, row in view.iterrows():
                rid = _clean_str(row.get("ID", ""))
                if rid:
                    lbl = f"{rid} — {_clean_str(row.get('Date', ''))} | {_clean_str(row.get('Game', ''))} ({_clean_str(row.get('Result', ''))})"
                    opts[lbl] = row
            if opts:
                pick = st.selectbox("Select Session", list(opts.keys()), key="arc_ed_sel")
                sel = opts[pick]
                sid = _clean_str(sel.get("ID", ""))

                with st.form(f"arc_ed_form_{sid}"):
                    ed_b = st.text_input("Key Blunder", value=_clean_str(sel.get("Key_Blunder", "")), key=f"arc_eb_{sid}")
                    ed_l = st.text_area("Lesson", value=_clean_str(sel.get("Lesson", "")), height=90, key=f"arc_el_{sid}")
                    if st.form_submit_button("Save Reflection", type="primary", use_container_width=True):
                        if update_row_by_id("Game_History", sid, {"Key_Blunder": ed_b.strip(), "Lesson": ed_l.strip()}):
                            st.toast(f"Updated {sid}")
                            st.rerun()

                pgn = _clean_str(sel.get("PGN_Or_Meta", ""))
                if pgn:
                    st.markdown("**Saved PGN / Metadata**")
                    st.code(pgn, language="text")

                conf = st.checkbox(f"Confirm permanent delete of `{sid}`", key=f"arc_del_chk_{sid}")
                if st.button("Delete Session", disabled=not conf, key=f"arc_del_btn_{sid}"):
                    if delete_row_by_id("Game_History", sid):
                        st.toast(f"Deleted {sid}")
                        st.rerun()
