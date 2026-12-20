import html
import random
import streamlit as st

from data_store import append_row, make_id, today_iso

SUITS = ["D", "C", "H", "S"]
SUIT_SYM = {"C": "♣", "D": "♦", "S": "♠", "H": "♥"}
RANKS = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"]
RVAL = {r: i for i, r in enumerate(RANKS, start=2)}


def _card_str(card: str) -> str:
    if card == "BJ":
        return "🃏 Big Joker"
    if card == "LJ":
        return "🃏 Little Joker"
    return f"{card[:-1]}{SUIT_SYM[card[-1]]}"


def _eff_suit(card: str) -> str:
    return "S" if card in ("BJ", "LJ") else card[-1]


def _trump_rank(card: str, rules: dict) -> int:
    if card == "BJ":
        return 200
    if card == "LJ":
        return 199
    if _eff_suit(card) != "S":
        return 0
    if rules.get("deuce_high") and card == "2S":
        return 190
    return 100 + RVAL[card[:-1]]


def _card_power(card: str, led_suit: str, rules: dict) -> int:
    tr = _trump_rank(card, rules)
    if tr > 0:
        return tr
    if _eff_suit(card) == led_suit:
        return 50 + RVAL[card[:-1]]
    return RVAL[card[:-1]]


def _sort_hand(hand: list[str], rules: dict) -> list[str]:
    order = {"D": 0, "C": 1, "H": 2, "S": 3}

    def key_fn(c: str):
        es = _eff_suit(c)
        if es == "S":
            return (3, _trump_rank(c, rules))
        return (order[es], RVAL[c[:-1]])

    return sorted(hand, key=key_fn)


def _legal_cards(hand: list[str], trick: list[tuple[int, str]], broken: bool, rules: dict) -> list[str]:
    if not trick:
        if not broken and not rules.get("lead_spades_anytime"):
            non_spades = [c for c in hand if _eff_suit(c) != "S"]
            if non_spades:
                return non_spades
        return list(hand)

    led_suit = _eff_suit(trick[0][1])
    follow = [c for c in hand if _eff_suit(c) == led_suit]
    return follow if follow else list(hand)


def _ai_estimate_bid(hand: list[str], rules: dict) -> int:
    bid = 0.0
    spades = [c for c in hand if _eff_suit(c) == "S"]
    for c in hand:
        if c in ("BJ", "LJ"):
            bid += 1.0
        elif _eff_suit(c) == "S":
            if rules.get("deuce_high") and c == "2S":
                bid += 1.0
            elif c == "AS":
                bid += 0.95
            elif c == "KS" and len(spades) >= 2:
                bid += 0.8
            elif c == "QS" and len(spades) >= 3:
                bid += 0.65
            elif len(spades) >= 4:
                bid += 0.45
        else:
            r = c[:-1]
            suit_len = sum(1 for x in hand if _eff_suit(x) == _eff_suit(c))
            if r == "A":
                bid += 0.85 if suit_len <= 4 else 0.6
            elif r == "K" and suit_len <= 4:
                bid += 0.55
    return max(1, min(8, round(bid)))


def _ai_play_card(seat: int, hand: list[str], trick: list[tuple[int, str]], broken: bool, rules: dict) -> str:
    legal = _legal_cards(hand, trick, broken, rules)
    if len(legal) == 1:
        return legal[0]

    if st.session_state.sp_diff == "Easy":
        return random.choice(legal)

    partner = (seat + 2) % 4
    partner_bid_nil = st.session_state.sp_bids[partner] == 0

    if not trick:
        # Lead high non-spade winners first, or low cards if covering partner's Nil
        if partner_bid_nil:
            return max(legal, key=lambda c: _card_power(c, _eff_suit(c), rules))
        non_s = [c for c in legal if _eff_suit(c) != "S"]
        pool = non_s if non_s else legal
        return max(pool, key=lambda c: RVAL[c[:-1]] if c not in ("BJ", "LJ") else 15)

    led_suit = _eff_suit(trick[0][1])
    cur_winner, cur_win_card = max(trick, key=lambda item: _card_power(item[1], led_suit, rules))
    cur_best_pow = _card_power(cur_win_card, led_suit, rules)

    beating = [c for c in legal if _card_power(c, led_suit, rules) > cur_best_pow]
    losing = [c for c in legal if _card_power(c, led_suit, rules) <= cur_best_pow]

    # If partner currently holds the trick and didn't bid Nil, dump lowest legal card
    if cur_winner == partner and not partner_bid_nil:
        return min(legal, key=lambda c: _card_power(c, led_suit, rules))

    # Otherwise try to win cheaply
    if beating:
        return min(beating, key=lambda c: _card_power(c, led_suit, rules))
    return min(losing, key=lambda c: _card_power(c, led_suit, rules))


def _active_rules_list(rules: dict) -> list[str]:
    out = []
    if rules.get("jokers_high"):
        out.append("Jokers High (Big/Little)")
    if rules.get("deuce_high"):
        out.append("2♠ High")
    if rules.get("allow_nil"):
        out.append("Nil Allowed")
    if rules.get("allow_blind_nil"):
        out.append("Blind Nil Allowed")
    if rules.get("bag_penalty"):
        out.append("10-Bag Penalty (-100)")
    if rules.get("lead_spades_anytime"):
        out.append("Lead Spades Anytime")
    if rules.get("short_250"):
        out.append("250-Pt Short Game")
    return out


def _deal_spades_hand() -> None:
    rules = st.session_state.sp_rules
    deck = [r + s for s in SUITS for r in RANKS]
    if rules.get("jokers_high"):
        deck.remove("2C")
        deck.remove("2D")
        deck.extend(["BJ", "LJ"])
    random.shuffle(deck)
    st.session_state.sp_hands = [_sort_hand(deck[i * 13 : (i + 1) * 13], rules) for i in range(4)]
    st.session_state.sp_bids = [0, 0, 0, 0]
    st.session_state.sp_blind = [False, False, False, False]
    st.session_state.sp_tricks_won = [0, 0, 0, 0]
    st.session_state.sp_trick = []
    st.session_state.sp_last_trick = []
    st.session_state.sp_trick_no = 0
    st.session_state.sp_broken = False
    st.session_state.sp_phase = "bid"
    st.session_state.sp_hand_summary = ""


def _resolve_trick() -> None:
    rules = st.session_state.sp_rules
    trick = st.session_state.sp_trick
    led_suit = _eff_suit(trick[0][1])
    win_seat, _ = max(trick, key=lambda item: _card_power(item[1], led_suit, rules))
    st.session_state.sp_tricks_won[win_seat] += 1
    st.session_state.sp_last_trick = list(trick)
    st.session_state.sp_trick = []
    st.session_state.sp_trick_no += 1

    if st.session_state.sp_trick_no >= 13:
        _score_spades_hand()
    else:
        st.session_state.sp_turn = win_seat
        _advance_ai_turns()


def _score_spades_hand() -> None:
    rules = st.session_state.sp_rules
    bids = st.session_state.sp_bids
    blind = st.session_state.sp_blind
    won = st.session_state.sp_tricks_won

    teams = [(0, 2, "Your Team (You + North)"), (1, 3, "Opponents (West + East)")]
    lines = []

    for t_idx, (s1, s2, label) in enumerate(teams):
        nil_delta = 0
        team_bid = 0
        team_won = 0
        for s in (s1, s2):
            if bids[s] == 0:
                val = 200 if blind[s] else 100
                nil_delta += val if won[s] == 0 else -val
                team_won += won[s]
            else:
                team_bid += bids[s]
                team_won += won[s]

        if team_won >= team_bid:
            over = team_won - team_bid
            pts = (team_bid * 10) + over + nil_delta
            st.session_state.sp_bags[t_idx] += over
            if rules.get("bag_penalty") and st.session_state.sp_bags[t_idx] >= 10:
                pts -= 100
                st.session_state.sp_bags[t_idx] -= 10
                lines.append(f"{label}: {pts:+d} pts (10-bag penalty!)")
            else:
                lines.append(f"{label}: {pts:+d} pts (bid {team_bid}, took {team_won})")
        else:
            pts = -(team_bid * 10) + nil_delta
            lines.append(f"{label}: {pts:+d} pts (set! bid {team_bid}, took {team_won})")

        st.session_state.sp_team_scores[t_idx] += pts

    st.session_state.sp_hand_summary = " • ".join(lines)
    target = 250 if rules.get("short_250") else 500
    s_us, s_them = st.session_state.sp_team_scores
    if (s_us >= target or s_them >= target) and s_us != s_them:
        st.session_state.sp_phase = "match_over"
        st.session_state.sp_result = "Win" if s_us > s_them else "Loss"
    else:
        st.session_state.sp_phase = "hand_over"


def _advance_ai_turns() -> None:
    rules = st.session_state.sp_rules
    while st.session_state.sp_phase == "play" and st.session_state.sp_turn != 0:
        seat = st.session_state.sp_turn
        hand = st.session_state.sp_hands[seat]
        card = _ai_play_card(seat, hand, st.session_state.sp_trick, st.session_state.sp_broken, rules)
        hand.remove(card)
        if _eff_suit(card) == "S":
            st.session_state.sp_broken = True
        st.session_state.sp_trick.append((seat, card))
        if len(st.session_state.sp_trick) == 4:
            _resolve_trick()
            break
        st.session_state.sp_turn = (seat + 1) % 4


def _init_spades_state() -> None:
    if "sp_team_scores" not in st.session_state:
        st.session_state.sp_diff = "Medium"
        st.session_state.sp_rules = {
            "jokers_high": False,
            "deuce_high": False,
            "allow_nil": True,
            "allow_blind_nil": False,
            "bag_penalty": True,
            "lead_spades_anytime": False,
            "short_250": False,
        }
        st.session_state.sp_team_scores = [0, 0]
        st.session_state.sp_bags = [0, 0]
        st.session_state.sp_hand_num = 0
        st.session_state.sp_result = None
        st.session_state.sp_saved = False
        _deal_spades_hand()


def render_spades_game() -> None:
    _init_spades_state()
    rules = st.session_state.sp_rules

    with st.expander("⚙️ House Rules & Alternate Variants (toggle before starting a new match)", expanded=False):
        r1, r2, r3 = st.columns(3)
        with r1:
            v_jok = st.checkbox("Jokers High (Big & Little Joker)", value=rules["jokers_high"], help="Replaces 2♣ & 2♦ with Big Joker (top trump) and Little Joker (2nd trump).", key="sp_r_jok")
            v_2s = st.checkbox("Deuce of Spades High (2♠)", value=rules["deuce_high"], help="2♠ ranks right below Jokers and above A♠.", key="sp_r_2s")
        with r2:
            v_nil = st.checkbox("Allow Nil (+100 / -100)", value=rules["allow_nil"], help="Allow bidding 0 tricks for a ±100 bonus/penalty.", key="sp_r_nil")
            v_bnil = st.checkbox("Allow Blind Nil (+200 / -200)", value=rules["allow_blind_nil"], help="Bid Nil before looking at your cards for ±200.", key="sp_r_bnil")
        with r3:
            v_bag = st.checkbox("Sandbag Penalty (-100 per 10 Bags)", value=rules["bag_penalty"], help="Uncheck if your family plays without overtrick bag penalties.", key="sp_r_bag")
            v_lead = st.checkbox("Lead Spades Anytime", value=rules["lead_spades_anytime"], help="Allow leading Spades on any trick without breaking first.", key="sp_r_lead")
            v_250 = st.checkbox("250-Point Short Game", value=rules["short_250"], help="Play to 250 points instead of 500.", key="sp_r_250")

    c1, c2 = st.columns([1.4, 1.1])
    with c1:
        pick_diff = st.selectbox("AI Difficulty", ["Easy", "Medium", "Hard"], index=["Easy", "Medium", "Hard"].index(st.session_state.sp_diff), key="sp_cfg_diff")
    with c2:
        st.write("")
        st.write("")
        if st.button("New Match (Apply Rules)", type="primary", use_container_width=True, key="sp_new_match"):
            st.session_state.sp_diff = pick_diff
            st.session_state.sp_rules = {
                "jokers_high": v_jok,
                "deuce_high": v_2s,
                "allow_nil": v_nil,
                "allow_blind_nil": v_bnil,
                "bag_penalty": v_bag,
                "lead_spades_anytime": v_lead,
                "short_250": v_250,
            }
            st.session_state.sp_team_scores = [0, 0]
            st.session_state.sp_bags = [0, 0]
            st.session_state.sp_hand_num = 0
            st.session_state.sp_result = None
            st.session_state.sp_saved = False
            _deal_spades_hand()
            st.rerun()

    active_variants = _active_rules_list(rules)
    target_pts = 250 if rules.get("short_250") else 500
    st.caption(
        f"First partnership to **{target_pts}** pts wins • "
        f"Active rules: **{', '.join(active_variants) if active_variants else 'Standard'}**"
    )

    # Team Scoreboard
    t1, t2 = st.columns(2)
    with t1:
        st.markdown(
            f'<div class="card">'
            f'<div class="card-label">Your Team (You + North AI)</div>'
            f'<div class="card-val">{st.session_state.sp_team_scores[0]} pts</div>'
            f'<div style="font-size:0.8rem;color:#9BA7B4;">Bags: {st.session_state.sp_bags[0]} • '
            f'Tricks this hand: {st.session_state.sp_tricks_won[0] + st.session_state.sp_tricks_won[2]} / '
            f'{st.session_state.sp_bids[0] + st.session_state.sp_bids[2]}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
    with t2:
        st.markdown(
            f'<div class="card-slate">'
            f'<div class="card-label">Opponents (West AI + East AI)</div>'
            f'<div class="card-val-light">{st.session_state.sp_team_scores[1]} pts</div>'
            f'<div style="font-size:0.8rem;color:#9BA7B4;">Bags: {st.session_state.sp_bags[1]} • '
            f'Tricks this hand: {st.session_state.sp_tricks_won[1] + st.session_state.sp_tricks_won[3]} / '
            f'{st.session_state.sp_bids[1] + st.session_state.sp_bids[3]}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

    phase = st.session_state.sp_phase
    my_hand = st.session_state.sp_hands[0]

    # --- BID PHASE ---
    if phase == "bid":
        st.markdown(f"#### Hand {st.session_state.sp_hand_num + 1} — Bidding")
        blind_mode = False
        if rules.get("allow_blind_nil"):
            blind_mode = st.checkbox("Declare Blind Nil before viewing hand (+200 / -200)", key=f"sp_bn_{st.session_state.sp_hand_num}")

        if not blind_mode:
            st.markdown("**Your Hand:** " + "  |  ".join(_card_str(c) for c in my_hand))
            min_b = 0 if rules.get("allow_nil") else 1
            my_bid = st.slider("Your Bid (0 = Nil)" if min_b == 0 else "Your Bid", min_b, 13, max(min_b, _ai_estimate_bid(my_hand, rules)), key=f"sp_bid_sl_{st.session_state.sp_hand_num}")
        else:
            my_bid = 0

        if st.button("Lock In Bid", type="primary", key="sp_bid_go"):
            st.session_state.sp_bids = [
                int(my_bid),
                _ai_estimate_bid(st.session_state.sp_hands[1], rules),
                _ai_estimate_bid(st.session_state.sp_hands[2], rules),
                _ai_estimate_bid(st.session_state.sp_hands[3], rules),
            ]
            st.session_state.sp_blind = [bool(blind_mode), False, False, False]
            st.session_state.sp_phase = "play"
            st.session_state.sp_turn = (st.session_state.sp_hand_num + 1) % 4
            _advance_ai_turns()
            st.rerun()
        return

    # --- TABLE / CURRENT TRICK ---
    seat_names = ["You (South)", "West AI", "North (Partner)", "East AI"]
    trick_map = {seat: _card_str(c) for seat, c in st.session_state.sp_trick}
    last_map = {seat: _card_str(c) for seat, c in st.session_state.sp_last_trick}
    s_cols = st.columns(4)
    for s in range(4):
        bid_lbl = "Blind Nil" if st.session_state.sp_blind[s] else ("Nil" if st.session_state.sp_bids[s] == 0 else str(st.session_state.sp_bids[s]))
        with s_cols[s]:
            st.markdown(
                f'<div class="card-slate" style="text-align:center;padding:10px;">'
                f'<div class="card-label">{html.escape(seat_names[s])}</div>'
                f'<div style="font-size:1.3rem;font-weight:700;color:#F3E5AB;">{html.escape(trick_map.get(s, "—"))}</div>'
                f'<div style="font-size:0.75rem;color:#9BA7B4;">Won {st.session_state.sp_tricks_won[s]} / Bid {bid_lbl} • Last: {html.escape(last_map.get(s, "—"))}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

    if phase == "play":
        st.caption(f"Trick **{st.session_state.sp_trick_no + 1} / 13** • Spades Broken: **{'Yes' if st.session_state.sp_broken else 'No'}**")
        legal = set(_legal_cards(my_hand, st.session_state.sp_trick, st.session_state.sp_broken, rules))
        st.markdown("#### Your Hand")
        cols = st.columns(7)
        for idx, card in enumerate(my_hand):
            ok = card in legal
            with cols[idx % 7]:
                if st.button(_card_str(card), key=f"sp_play_{st.session_state.sp_trick_no}_{card}", disabled=not ok, use_container_width=True):
                    my_hand.remove(card)
                    if _eff_suit(card) == "S":
                        st.session_state.sp_broken = True
                    st.session_state.sp_trick.append((0, card))
                    if len(st.session_state.sp_trick) == 4:
                        _resolve_trick()
                    else:
                        st.session_state.sp_turn = 1
                        _advance_ai_turns()
                    st.rerun()

    elif phase == "hand_over":
        st.success(st.session_state.sp_hand_summary)
        if st.button("Deal Next Hand", type="primary", use_container_width=True, key="sp_next_hand"):
            st.session_state.sp_hand_num += 1
            _deal_spades_hand()
            st.rerun()

    elif phase == "match_over":
        st.success(st.session_state.sp_hand_summary)
        res = st.session_state.sp_result
        score_line = f"Us {st.session_state.sp_team_scores[0]} – Them {st.session_state.sp_team_scores[1]}"
        if res == "Win":
            st.success(f"**Match Over — Your Team Wins!** ({score_line})")
        else:
            st.error(f"**Match Over — Opponents Win.** ({score_line})")

        if st.session_state.sp_saved:
            st.info("Match saved to `Game_History`.")
        else:
            with st.form("sp_save_form"):
                blunder = st.text_input("Key Blunder (optional)", key="sp_blunder")
                lesson = st.text_input("Lesson / Takeaway (optional)", key="sp_lesson")
                if st.form_submit_button("Save Match to Game_History", type="primary", use_container_width=True):
                    rules_meta = ", ".join(active_variants) if active_variants else "Standard"
                    if append_row(
                        "Game_History",
                        {
                            "ID": make_id("GM"),
                            "Date": today_iso(),
                            "Game": "Spades",
                            "Difficulty": st.session_state.sp_diff,
                            "Result": res,
                            "Score_Or_Moves": score_line,
                            "Key_Blunder": blunder.strip(),
                            "Lesson": lesson.strip(),
                            "PGN_Or_Meta": f"Rules: {rules_meta} | Hands: {st.session_state.sp_hand_num + 1}",
                        },
                    ):
                        st.session_state.sp_saved = True
                        st.toast("Spades match saved!")
                        st.rerun()
