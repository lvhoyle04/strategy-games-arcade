import html
import random
import streamlit as st

from data_store import append_row, make_id, today_iso

SUITS = ["C", "D", "S", "H"]
SUIT_SYM = {"C": "♣", "D": "♦", "S": "♠", "H": "♥"}
RANKS = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"]
RVAL = {r: i for i, r in enumerate(RANKS, start=2)}
PASS_DIRS = ["Left", "Right", "Across", "Hold (No Pass)"]


def _card_str(card: str) -> str:
    return f"{card[:-1]}{SUIT_SYM[card[-1]]}"


def _sort_hand(hand: list[str]) -> list[str]:
    order = {"C": 0, "D": 1, "S": 2, "H": 3}
    return sorted(hand, key=lambda c: (order[c[-1]], RVAL[c[:-1]]))


def _card_pts(card: str, rules: dict) -> int:
    if card == "QS":
        return 13
    if rules.get("jd_minus_10") and card == "JD":
        return -10
    if card.endswith("H"):
        return 1
    return 0


def _legal_cards(hand: list[str], trick: list[tuple[int, str]], trick_no: int, broken: bool, rules: dict) -> list[str]:
    if not trick:
        if trick_no == 0 and "2C" in hand:
            return ["2C"]
        if not broken:
            non_hearts = [c for c in hand if not c.endswith("H")]
            if non_hearts:
                return non_hearts
        return list(hand)

    led_suit = trick[0][1][-1]
    follow = [c for c in hand if c[-1] == led_suit]
    if follow:
        return follow

    if trick_no == 0 and not rules.get("blood_first_trick"):
        safe = [c for c in hand if not c.endswith("H") and c != "QS"]
        if safe:
            return safe
    return list(hand)


def _ai_choose_pass(hand: list[str], rules: dict) -> list[str]:
    # Pass dangerous high spades, high hearts, and high clubs/diamonds
    def danger(c: str) -> int:
        r, s = c[:-1], c[-1]
        v = RVAL[r]
        if c == "QS":
            return 100
        if c in ("AS", "KS"):
            return 90 + v
        if rules.get("jd_minus_10") and c == "JD":
            return -50  # Keep Jack of Diamonds!
        if s == "H":
            return 60 + v
        return v

    ranked = sorted(hand, key=danger, reverse=True)
    return ranked[:3]


def _ai_play_card(seat: int, hand: list[str], trick: list[tuple[int, str]], trick_no: int, broken: bool, rules: dict) -> str:
    legal = _legal_cards(hand, trick, trick_no, broken, rules)
    if len(legal) == 1:
        return legal[0]

    diff = st.session_state.ht_diff
    if diff == "Easy":
        return random.choice(legal)

    # Leading a trick
    if not trick:
        # Try to flush out Q♠ safely if holding low spades
        low_spades = [c for c in legal if c.endswith("S") and RVAL[c[:-1]] < 12]
        if low_spades and diff == "Hard" and random.random() < 0.55:
            return min(low_spades, key=lambda c: RVAL[c[:-1]])
        non_pts = [c for c in legal if _card_pts(c, rules) <= 0]
        pool = non_pts if non_pts else legal
        return min(pool, key=lambda c: RVAL[c[:-1]])

    led_suit = trick[0][1][-1]
    led_cards = [c for _, c in trick if c[-1] == led_suit]
    high_led = max(RVAL[c[:-1]] for c in led_cards)
    trick_pts = sum(_card_pts(c, rules) for _, c in trick)
    is_last = len(trick) == 3

    follow = [c for c in legal if c[-1] == led_suit]
    if follow:
        under = [c for c in follow if RVAL[c[:-1]] < high_led]
        if under:
            # Play highest card that still ducks under current winner
            pick = max(under, key=lambda c: RVAL[c[:-1]])
            if pick == "QS" and len(under) > 1:
                under_no_q = [c for c in under if c != "QS"]
                return max(under_no_q, key=lambda c: RVAL[c[:-1]])
            return pick
        # Forced to overtake: if last seat and zero penalty points on table, dump highest non-QS
        if is_last and trick_pts == 0:
            safe_hi = [c for c in follow if c != "QS"]
            return max(safe_hi or follow, key=lambda c: RVAL[c[:-1]])
        return min(follow, key=lambda c: RVAL[c[:-1]])

    # Void in led suit: dump Q♠, then high spades (AS/KS), then highest hearts!
    if "QS" in legal:
        return "QS"
    hi_spades = [c for c in legal if c in ("AS", "KS")]
    if hi_spades:
        return max(hi_spades, key=lambda c: RVAL[c[:-1]])
    hearts = [c for c in legal if c.endswith("H")]
    if hearts:
        return max(hearts, key=lambda c: RVAL[c[:-1]])
    non_jd = [c for c in legal if not (rules.get("jd_minus_10") and c == "JD")]
    return max(non_jd or legal, key=lambda c: RVAL[c[:-1]])


def _active_rules_list(rules: dict) -> list[str]:
    labels = []
    if rules.get("jd_minus_10"):
        labels.append("Jack of Diamonds (-10 pts)")
    if rules.get("qs_breaks_hearts"):
        labels.append("Q♠ Breaks Hearts")
    if rules.get("blood_first_trick"):
        labels.append("Blood on Trick 1")
    if rules.get("no_passing"):
        labels.append("No Passing")
    if rules.get("moon_subtract"):
        labels.append("Shoot Moon: -26 Self")
    if rules.get("quick_50"):
        labels.append("50-Pt Quick Game")
    return labels


def _deal_hearts_hand() -> None:
    rules = st.session_state.ht_rules
    deck = [r + s for s in SUITS for r in RANKS]
    random.shuffle(deck)
    hands = [_sort_hand(deck[i * 13 : (i + 1) * 13]) for i in range(4)]
    st.session_state.ht_hands = hands
    st.session_state.ht_taken = [[], [], [], []]
    st.session_state.ht_trick = []
    st.session_state.ht_last_trick = []
    st.session_state.ht_trick_no = 0
    st.session_state.ht_broken = False
    st.session_state.ht_pass_sel = []
    st.session_state.ht_hand_summary = ""

    hand_idx = st.session_state.ht_hand_num
    pass_dir = "Hold (No Pass)" if rules.get("no_passing") else PASS_DIRS[hand_idx % 4]
    st.session_state.ht_pass_dir = pass_dir

    if pass_dir == "Hold (No Pass)":
        st.session_state.ht_phase = "play"
        _start_first_trick()
    else:
        st.session_state.ht_phase = "pass"


def _start_first_trick() -> None:
    hands = st.session_state.ht_hands
    leader = 0
    for s in range(4):
        if "2C" in hands[s]:
            leader = s
            break
    st.session_state.ht_turn = leader
    _advance_ai_turns()


def _resolve_trick() -> None:
    rules = st.session_state.ht_rules
    trick = st.session_state.ht_trick
    led_suit = trick[0][1][-1]
    win_seat, win_card = max(
        (item for item in trick if item[1][-1] == led_suit),
        key=lambda item: RVAL[item[1][:-1]],
    )
    st.session_state.ht_taken[win_seat].extend(c for _, c in trick)
    st.session_state.ht_last_trick = list(trick)
    st.session_state.ht_trick = []
    st.session_state.ht_trick_no += 1

    if st.session_state.ht_trick_no >= 13:
        _score_hand()
    else:
        st.session_state.ht_turn = win_seat
        _advance_ai_turns()


def _score_hand() -> None:
    rules = st.session_state.ht_rules
    taken = st.session_state.ht_taken
    raw_pts = [0, 0, 0, 0]
    moon_shooter = None

    for s in range(4):
        hearts_and_q = sum(1 for c in taken[s] if c.endswith("H")) + (13 if "QS" in taken[s] else 0)
        if hearts_and_q == 26:
            moon_shooter = s
        raw_pts[s] = sum(_card_pts(c, rules) for c in taken[s])

    names = ["You", "West", "North", "East"]
    delta = [0, 0, 0, 0]
    if moon_shooter is not None:
        if rules.get("moon_subtract"):
            for s in range(4):
                jd_bonus = -10 if (rules.get("jd_minus_10") and "JD" in taken[s]) else 0
                delta[s] = (-26 if s == moon_shooter else 0) + jd_bonus
            summary = f"🌙 **{names[moon_shooter]} Shot the Moon!** (-26 pts to {names[moon_shooter]})."
        else:
            for s in range(4):
                jd_bonus = -10 if (rules.get("jd_minus_10") and "JD" in taken[s]) else 0
                delta[s] = (0 if s == moon_shooter else 26) + jd_bonus
            summary = f"🌙 **{names[moon_shooter]} Shot the Moon!** (+26 pts to everyone else)."
    else:
        delta = raw_pts
        summary = "Hand points: " + " • ".join(f"{names[s]}: {delta[s]:+d}" for s in range(4))

    for s in range(4):
        st.session_state.ht_scores[s] += delta[s]

    st.session_state.ht_hand_summary = summary
    target = 50 if rules.get("quick_50") else 100
    if max(st.session_state.ht_scores) >= target:
        st.session_state.ht_phase = "match_over"
        my_score = st.session_state.ht_scores[0]
        min_score = min(st.session_state.ht_scores)
        st.session_state.ht_result = "Win" if my_score == min_score else "Loss"
    else:
        st.session_state.ht_phase = "hand_over"


def _advance_ai_turns() -> None:
    rules = st.session_state.ht_rules
    while st.session_state.ht_phase == "play" and st.session_state.ht_turn != 0:
        seat = st.session_state.ht_turn
        hand = st.session_state.ht_hands[seat]
        card = _ai_play_card(
            seat,
            hand,
            st.session_state.ht_trick,
            st.session_state.ht_trick_no,
            st.session_state.ht_broken,
            rules,
        )
        hand.remove(card)
        if card.endswith("H") or (rules.get("qs_breaks_hearts") and card == "QS"):
            st.session_state.ht_broken = True
        st.session_state.ht_trick.append((seat, card))
        if len(st.session_state.ht_trick) == 4:
            _resolve_trick()
            break
        st.session_state.ht_turn = (seat + 1) % 4


def _init_hearts_state() -> None:
    if "ht_scores" not in st.session_state:
        st.session_state.ht_diff = "Medium"
        st.session_state.ht_rules = {
            "jd_minus_10": False,
            "qs_breaks_hearts": True,
            "blood_first_trick": False,
            "no_passing": False,
            "moon_subtract": False,
            "quick_50": False,
        }
        st.session_state.ht_scores = [0, 0, 0, 0]
        st.session_state.ht_hand_num = 0
        st.session_state.ht_result = None
        st.session_state.ht_saved = False
        _deal_hearts_hand()


def render_hearts_game() -> None:
    _init_hearts_state()
    rules = st.session_state.ht_rules

    with st.expander("⚙️ House Rules & Alternate Variants (toggle before starting a new match)", expanded=False):
        r1, r2, r3 = st.columns(3)
        with r1:
            v_jd = st.checkbox("Jack of Diamonds (-10 pts)", value=rules["jd_minus_10"], help="Omnibus rule: capturing J♦ subtracts 10 points.", key="ht_r_jd")
            v_qs = st.checkbox("Queen of Spades Breaks Hearts", value=rules["qs_breaks_hearts"], help="Playing Q♠ allows leading Hearts on subsequent tricks.", key="ht_r_qs")
        with r2:
            v_blood = st.checkbox("Blood on the First Trick", value=rules["blood_first_trick"], help="Allows dumping Hearts or Q♠ on Trick 1 if void in Clubs.", key="ht_r_bl")
            v_nopass = st.checkbox("No Passing", value=rules["no_passing"], help="Skip the 3-card pass at the start of each hand.", key="ht_r_np")
        with r3:
            v_moon = st.checkbox("Shoot Moon: Subtract 26 from Self", value=rules["moon_subtract"], help="Shooter loses 26 points instead of adding 26 to opponents.", key="ht_r_mn")
            v_50 = st.checkbox("50-Point Quick Game", value=rules["quick_50"], help="End match at 50 points instead of 100.", key="ht_r_50")

    c1, c2 = st.columns([1.4, 1.1])
    with c1:
        pick_diff = st.selectbox("AI Difficulty", ["Easy", "Medium", "Hard"], index=["Easy", "Medium", "Hard"].index(st.session_state.ht_diff), key="ht_cfg_diff")
    with c2:
        st.write("")
        st.write("")
        if st.button("New Match (Apply Rules)", type="primary", use_container_width=True, key="ht_new_match"):
            st.session_state.ht_diff = pick_diff
            st.session_state.ht_rules = {
                "jd_minus_10": v_jd,
                "qs_breaks_hearts": v_qs,
                "blood_first_trick": v_blood,
                "no_passing": v_nopass,
                "moon_subtract": v_moon,
                "quick_50": v_50,
            }
            st.session_state.ht_scores = [0, 0, 0, 0]
            st.session_state.ht_hand_num = 0
            st.session_state.ht_result = None
            st.session_state.ht_saved = False
            _deal_hearts_hand()
            st.rerun()

    active_variants = _active_rules_list(rules)
    target_pts = 50 if rules.get("quick_50") else 100
    st.caption(
        f"Lowest score wins (match ends at **{target_pts}** pts) • "
        f"Active rules: **{', '.join(active_variants) if active_variants else 'Standard'}**"
    )

    # Scoreboard
    names = ["You (South)", "West AI", "North AI", "East AI"]
    sc_cols = st.columns(4)
    for i in range(4):
        hand_pts = sum(_card_pts(c, rules) for c in st.session_state.ht_taken[i])
        with sc_cols[i]:
            st.markdown(
                f'<div class="card-slate" style="padding:10px 12px;">'
                f'<div class="card-label">{html.escape(names[i])}</div>'
                f'<div class="card-val">{st.session_state.ht_scores[i]} pts</div>'
                f'<div style="font-size:0.78rem;color:#9BA7B4;">This hand: {hand_pts:+d} pts</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

    phase = st.session_state.ht_phase
    my_hand = st.session_state.ht_hands[0]

    # --- PASS PHASE ---
    if phase == "pass":
        pdir = st.session_state.ht_pass_dir
        sel = st.session_state.ht_pass_sel
        st.info(f"**Hand {st.session_state.ht_hand_num + 1} — Pass 3 Cards ({pdir})** • Selected: **{len(sel)} / 3**")
        cols = st.columns(7)
        for idx, card in enumerate(my_hand):
            is_sel = card in sel
            lbl = f"✓ {_card_str(card)}" if is_sel else _card_str(card)
            with cols[idx % 7]:
                if st.button(lbl, key=f"ht_pass_{card}", type="primary" if is_sel else "secondary", use_container_width=True):
                    if is_sel:
                        sel.remove(card)
                    elif len(sel) < 3:
                        sel.append(card)
                    st.rerun()

        if st.button("Confirm Pass", type="primary", disabled=len(sel) != 3, key="ht_pass_go"):
            passes = [list(sel)] + [_ai_choose_pass(st.session_state.ht_hands[s], rules) for s in range(1, 4)]
            for s in range(4):
                for c in passes[s]:
                    st.session_state.ht_hands[s].remove(c)
            offset = 1 if pdir == "Left" else (3 if pdir == "Right" else 2)
            for s in range(4):
                dest = (s + offset) % 4
                st.session_state.ht_hands[dest] = _sort_hand(st.session_state.ht_hands[dest] + passes[s])
            st.session_state.ht_pass_sel = []
            st.session_state.ht_phase = "play"
            _start_first_trick()
            st.rerun()
        return

    # --- TABLE / CURRENT TRICK ---
    trick_map = {seat: _card_str(c) for seat, c in st.session_state.ht_trick}
    last_map = {seat: _card_str(c) for seat, c in st.session_state.ht_last_trick}
    t_cols = st.columns(4)
    for s in range(4):
        with t_cols[s]:
            cur_c = trick_map.get(s, "—")
            prev_c = last_map.get(s, "—")
            st.markdown(
                f'<div class="card" style="text-align:center;padding:10px;">'
                f'<div class="card-label">{html.escape(names[s])}</div>'
                f'<div style="font-size:1.35rem;font-weight:700;color:#F3E5AB;">{html.escape(cur_c)}</div>'
                f'<div style="font-size:0.74rem;color:#9BA7B4;">Last trick: {html.escape(prev_c)}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

    if phase == "play":
        st.caption(f"Trick **{st.session_state.ht_trick_no + 1} / 13** • Hearts Broken: **{'Yes' if st.session_state.ht_broken else 'No'}**")
        legal = set(_legal_cards(my_hand, st.session_state.ht_trick, st.session_state.ht_trick_no, st.session_state.ht_broken, rules))
        st.markdown("#### Your Hand")
        cols = st.columns(7)
        for idx, card in enumerate(my_hand):
            ok = card in legal
            with cols[idx % 7]:
                if st.button(_card_str(card), key=f"ht_play_{st.session_state.ht_trick_no}_{card}", disabled=not ok, use_container_width=True):
                    my_hand.remove(card)
                    if card.endswith("H") or (rules.get("qs_breaks_hearts") and card == "QS"):
                        st.session_state.ht_broken = True
                    st.session_state.ht_trick.append((0, card))
                    if len(st.session_state.ht_trick) == 4:
                        _resolve_trick()
                    else:
                        st.session_state.ht_turn = 1
                        _advance_ai_turns()
                    st.rerun()

    elif phase == "hand_over":
        st.success(st.session_state.ht_hand_summary)
        if st.button("Deal Next Hand", type="primary", use_container_width=True, key="ht_next_hand"):
            st.session_state.ht_hand_num += 1
            _deal_hearts_hand()
            st.rerun()

    elif phase == "match_over":
        st.success(st.session_state.ht_hand_summary)
        res = st.session_state.ht_result
        score_line = f"You {st.session_state.ht_scores[0]} | W {st.session_state.ht_scores[1]} | N {st.session_state.ht_scores[2]} | E {st.session_state.ht_scores[3]}"
        if res == "Win":
            st.success(f"**Match Over — You Win!** ({score_line})")
        else:
            st.error(f"**Match Over — You Lost.** ({score_line})")

        if st.session_state.ht_saved:
            st.info("Match saved to `Game_History`.")
        else:
            with st.form("ht_save_form"):
                blunder = st.text_input("Key Blunder (optional)", key="ht_blunder")
                lesson = st.text_input("Lesson / Takeaway (optional)", key="ht_lesson")
                if st.form_submit_button("Save Match to Game_History", type="primary", use_container_width=True):
                    rules_meta = ", ".join(active_variants) if active_variants else "Standard"
                    if append_row(
                        "Game_History",
                        {
                            "ID": make_id("GM"),
                            "Date": today_iso(),
                            "Game": "Hearts",
                            "Difficulty": st.session_state.ht_diff,
                            "Result": res,
                            "Score_Or_Moves": score_line,
                            "Key_Blunder": blunder.strip(),
                            "Lesson": lesson.strip(),
                            "PGN_Or_Meta": f"Rules: {rules_meta} | Hands: {st.session_state.ht_hand_num + 1}",
                        },
                    ):
                        st.session_state.ht_saved = True
                        st.toast("Hearts match saved!")
                        st.rerun()
