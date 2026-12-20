import html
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
    "Hearts",
    "Spades",
    "Euchre",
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

RULES_GUIDE = [
    {
        "game": "Hearts",
        "kind": "Arcade Card Game",
        "baseline": "4-player, 52-card deck. Lowest score wins (match ends at 100 pts). Hearts = 1 pt each, Queen of Spades = 13 pts. 2♣ leads Trick 1; pass 3 cards rotating Left → Right → Across → Hold.",
        "variants": [
            ("Jack of Diamonds (-10 pts)", "Omnibus rule: capturing J♦ subtracts 10 points from your score (stacks with Shoot the Moon: -36 if subtracting, or -10 while others take +26)."),
            ("Queen of Spades Breaks Hearts", "Playing Q♠ unlocks leading Hearts on subsequent tricks."),
            ("Blood on the First Trick", "Allows dumping Hearts or Q♠ on Trick 1 when void in Clubs."),
            ("No Passing", "Skips the 3-card pass and starts straight with the 2♣ lead."),
            ("Shoot the Moon Scoring", "Choose Each Time (shooter picks -26 self or +26 others; -36 or -10/+26 with J♦), Always +26 Others, or Always -26 Self."),
            ("50-Point Quick Game", "Ends the match once anyone reaches 50 points instead of 100."),
        ],
    },
    {
        "game": "Spades",
        "kind": "Arcade Card Game",
        "baseline": "2v2 partnership to 500 pts. Spades are always trump; bid tricks combined per team. Overtricks count as bags (-100 per 10 bags). Getting set loses 10× your bid.",
        "variants": [
            ("Jokers High (Big & Little Joker)", "Replaces 2♣ and 2♦ with Big Joker (highest trump) and Little Joker (2nd highest trump)."),
            ("Deuce of Spades High (2♠)", "Promotes 2♠ directly below Jokers and above A♠."),
            ("Allow Nil / Blind Nil", "Allows bidding 0 tricks for ±100 (or ±200 before viewing your hand)."),
            ("Sandbag Penalty (-100 per 10 Bags)", "Uncheck for family tables that do not penalize overtricks."),
            ("Lead Spades Anytime", "Removes the requirement to break Spades before leading them."),
            ("250-Point Short Game", "Ends the match at 250 points instead of 500."),
        ],
    },
    {
        "game": "Euchre",
        "kind": "Arcade Card Game",
        "baseline": "2v2 partnership, 24-card deck (9–A), first to 10 pts. Right Bower (J of trump) beats Left Bower (J of same color), then A–K–Q–10–9. Sweeping all 5 tricks scores 2 (or 4 alone); getting euchred gives defenders 2.",
        "variants": [
            ("Stick the Dealer", "Dealer is forced to call trump if everyone passes in Round 2."),
            ("Canadian Loner", "Ordering up your partner when they are dealer forces you to go alone."),
            ("Allow No Trump", "Adds 'No Trump' (Aces high, no bowers) as a Round 2 bid option."),
            ("Farmer's Hand Redeal", "Automatically redeals if any player receives four or more 9s/10s."),
            ("5-Point Quick Game", "First team to 5 points wins instead of 10."),
        ],
    },
    {
        "game": "Chess",
        "kind": "Arcade Board Game",
        "baseline": "Standard international rules, castling, en passant, promotion, checkmate, stalemate, 50-move/repetition claim.",
        "variants": [
            ("Chess960 (Fischer Random)", "Randomizes the starting back rank symmetrically while preserving standard castling destinations."),
            ("King of the Hill", "Moving your king onto d4, e4, d5, or e5 wins immediately (highlighted in green)."),
            ("Three-Check", "First player to deliver 3 checks wins immediately."),
            ("No Castling", "Strips castling rights for both sides from Move 1."),
        ],
    },
    {
        "game": "Connect 4",
        "kind": "Arcade Board Game",
        "baseline": "6 rows × 7 columns. First player to connect 4 discs horizontally, vertically, or diagonally wins.",
        "variants": [
            ("5-in-a-Row (8×7 Grid)", "Expands the board to 8 columns × 7 rows and requires 5 connected discs."),
            ("Wrap-Around Columns", "Connects the left and right edges so lines can wrap across column 7→1."),
            ("PopOut", "Lets either player pop their own bottom disc out of a column instead of dropping (simultaneous lines go to the mover)."),
        ],
    },
    {
        "game": "Reversi",
        "kind": "Arcade Board Game",
        "baseline": "8×8 board. Flip bracketed opponent discs; most discs when neither player can move wins.",
        "variants": [
            ("Anti-Reversi (Misère)", "Fewest discs at the end wins; AI adjusts strategy to shed discs."),
            ("6×6 Quick Board", "Compact 36-square board for fast matches."),
            ("4-Corner Handicap", "Pre-fills all 4 corners for either You or AI before Turn 1."),
        ],
    },
    {
        "game": "Dominion",
        "kind": "Tabletop House Rules Reference",
        "baseline": "10 Kingdom piles, 10-card starting deck (7 Copper, 3 Estate), 1 Action / 1 Buy per turn.",
        "variants": [
            ("Randomizer / Black Market", "Track expansion combo sets (e.g., Cornucopia & Guilds or Nocturne) in PGN/Meta."),
            ("Colony / Platinum Toggle", "Standard optional add-on when mixing expansions."),
            ("No Attack / Friendly Kingdom", "Common family rule swapping out heavy Discard/Curse attacks for quicker games."),
        ],
    },
    {
        "game": "Catan: Seafarers",
        "kind": "Tabletop House Rules Reference",
        "baseline": "Standard island placement, 7 rolls activate robber, victory target depends on scenario.",
        "variants": [
            ("Friendly Robber", "Robber cannot target players with only 2 VP until everyone has more."),
            ("Double-Six / Reroll 2s & 12s", "Reroll extreme resource droughts on early rounds to speed up family pacing."),
            ("Fixed First Placement", "Reveal numbers before initial settlements rather than building blind."),
        ],
    },
    {
        "game": "BANG! (+ The Bullet! / High Noon)",
        "kind": "Tabletop House Rules Reference",
        "baseline": "Hidden roles (Sheriff, Deputy, Outlaw, Renegade) with High Noon events flipping from round 2 onward.",
        "variants": [
            ("First-Round Shield", "House rule banning lethal attacks on unknown players during Round 1."),
            ("No Event Cards", "Skip High Noon deck for faster pure-character rounds."),
            ("Distance Clarification", "Double-check Mustang (+1 def) vs. Scope (-1 range) before shooting."),
        ],
    },
    {
        "game": "Texas Hold'em & Wits & Wagers",
        "kind": "Tabletop House Rules Reference",
        "baseline": "Standard poker hand rankings (Ace does not wrap) and Wits & Wagers highest-without-going-over betting.",
        "variants": [
            ("Bomb Pots / Run-It-Twice", "Log table twists inside the PGN/Meta field when playing outside the Poker League app."),
            ("Straddle / Blind Caps", "Note house blind structure or ante overrides before dealing."),
        ],
    },
]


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
        st.info("Play any Arcade game or log a tabletop session to build your stats chart.")
        return

    tmp = df.copy()
    tmp["_game"] = tmp["Game"].apply(lambda v: _clean_str(v) or "Unknown")
    tmp["_res"] = tmp["Result"].apply(lambda v: _clean_str(v).title() or "Completed")

    grouped = tmp.groupby(["_game", "_res"], as_index=False).size()
    games = sorted(grouped["_game"].unique())
    colors = {"Win": "#4ADE80", "Loss": "#F87171", "Draw": "#FBBF24", "Completed": "#60A5FA"}

    fig = go.Figure()
    for res_name in ["Win", "Loss", "Draw", "Completed"]:
        sub = grouped[grouped["_res"] == res_name]
        if sub.empty:
            continue
        counts_map = dict(zip(sub["_game"], sub["size"]))
        fig.add_trace(
            go.Bar(x=games, y=[counts_map.get(g, 0) for g in games], name=res_name, marker_color=colors.get(res_name, "#94A3B8"))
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


def _render_rules_guide() -> None:
    st.markdown("#### House Rules & Alternate Variants Guide")
    st.caption("Quick cheat sheet for every variant built into the Arcade—plus common family twists for your tabletop games.")

    q = st.text_input("Search game or variant name (e.g., Jack of Diamonds, Canadian Loner, PopOut, Anti-Reversi)", key="arc_rg_q")
    ql = q.strip().lower()

    shown = 0
    for item in RULES_GUIDE:
        blob = " ".join([item["game"], item["kind"], item["baseline"]] + [f"{k} {v}" for k, v in item["variants"]]).lower()
        if ql and ql not in blob:
            continue
        shown += 1
        var_items = "".join(
            f"<li style='margin-bottom:4px;'><b style='color:#F3E5AB;'>{html.escape(k)}:</b> {html.escape(v)}</li>"
            for k, v in item["variants"]
        )
        st.markdown(
            f'<div class="card-slate">'
            f'<div class="card-label">{html.escape(item["kind"])}</div>'
            f'<div style="font-size:1.15rem;font-weight:700;color:#F8FAFC;margin:2px 0 6px 0;">{html.escape(item["game"])}</div>'
            f'<div style="font-size:0.88rem;color:#C9D1D9;margin-bottom:8px;"><b>Baseline:</b> {html.escape(item["baseline"])}</div>'
            f'<ul style="margin:0 0 2px 18px;color:#E6EDF3;font-size:0.88rem;">{var_items}</ul>'
            f'</div>',
            unsafe_allow_html=True,
        )

    if shown == 0:
        st.info("No matching games or house rules found.")


def render_lobby() -> None:
    h_l, h_r = st.columns([4, 1])
    with h_l:
        st.subheader("Arcade Lobby & Session History")
        st.caption("Tracks every bot match (with active house rules) and logged tabletop night in `Game_History`.")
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
        kpi_card("Arcade Roster", "6 + Poker", "Chess • C4 • Reversi • Hearts • Spades • Euchre", gold=False)

    t_over, t_log, t_hist, t_rules = st.tabs([
        "Overview & Links",
        "Log Tabletop / External Game",
        "History & Reflections",
        "House Rules & Variants Guide",
    ])

    with t_over:
        cl, cr = st.columns([1.4, 1])
        with cl:
            st.markdown("#### Results by Game")
            _render_breakdown_chart(df)
        with cr:
            st.markdown("#### Quick Launch")
            st.caption("Use the top bar for Chess, Connect 4, Reversi, Hearts, Spades, and Euchre, or jump to your connected apps:")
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
            g_meta = st.text_input("House Rules / Expansions / PGN (optional)", placeholder="e.g., Jack of Diamonds -10, Shooter Chooses Moon", key="arc_m_meta")

            if st.form_submit_button("Save Session to Game_History", type="primary", use_container_width=True):
                game_name = g_custom.strip() if g_pick.startswith("Other") else g_pick
                if not game_name:
                    st.warning("Enter a game name before saving.")
                else:
                    gid = make_id("GM")
                    if append_row(
                        "Game_History",
                        {
                            "ID": gid,
                            "Date": g_date.isoformat(),
                            "Game": game_name,
                            "Difficulty": g_diff.strip(),
                            "Result": g_res,
                            "Score_Or_Moves": g_score.strip(),
                            "Key_Blunder": g_blunder.strip(),
                            "Lesson": g_lesson.strip(),
                            "PGN_Or_Meta": g_meta.strip(),
                        },
                    ):
                        st.toast(f"Saved {game_name} ({gid})")
                        st.rerun()

    with t_hist:
        if df.empty:
            st.info("No sessions recorded yet.")
        else:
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
                        st.markdown("**Saved Rules / PGN / Metadata**")
                        st.code(pgn, language="text")

                    conf = st.checkbox(f"Confirm permanent delete of `{sid}`", key=f"arc_del_chk_{sid}")
                    if st.button("Delete Session", disabled=not conf, key=f"arc_del_btn_{sid}"):
                        if delete_row_by_id("Game_History", sid):
                            st.toast(f"Deleted {sid}")
                            st.rerun()

    with t_rules:
        _render_rules_guide()
