import html
import random
import streamlit as st

from data_store import append_row, make_id, today_iso

SUITS = ["S", "H", "D", "C"]
SUIT_SYM = {"S": "♠", "H": "♥", "D": "♦", "C": "♣"}
SUIT_NAME = {"S": "Spades", "H": "Hearts", "D": "Diamonds", "C": "Clubs", "NT": "No Trump"}
RANKS = ["9", "10", "J", "Q", "K", "A"]
RVAL = {"9": 9, "10": 10, "J": 11, "Q": 12, "K": 13, "A": 14}
SAME_COLOR = {"S": "C", "C": "S", "H": "D", "D": "H"}


def _card_str(card: str) -> str:
    return f"{card[:-1]}{SUIT_SYM[card[-1]]}"


def _eff_suit(card: str, trump: str | None) -> str:
    if not trump or trump == "NT":
        return card[-1]
    r, s = card[:-1], card[-1]
    if r == "J" and s == SAME_COLOR[trump]:
        return trump
    return s


def _card_power(card: str, trump: str | None, led_suit: str) -> int:
    r, s = card[:-1], card[-1]
    if trump and trump != "NT":
        if r == "J" and s == trump:
            return 100  # Right Bower
        if r == "J" and s == SAME_COLOR[trump]:
            return 99   # Left Bower
        if _eff_suit(card, trump) == trump:
            return 50 + RVAL[r]
    if _eff_suit(card, trump) == led_suit:
        return 20 + RVAL[r]
    return RVAL[r]


def _sort_hand(hand: list[str], trump: str | None = None) -> list[str]:
    order = {"S": 0, "H": 1, "C": 2, "D": 3}

    def key_fn(c: str):
        es = _eff_suit(c, trump)
        if trump and trump != "NT" and es == trump:
            return (-1, -_card_power(c, trump, trump))
        return (order[es], -RVAL[c[:-1]])

    return sorted(hand, key=key_fn)


def _is_farmers_hand(hand: list[str]) -> bool:
    low = sum(1 for c in hand if c[:-1] in ("9", "10"))
    return low >= 4


def _legal_cards(hand: list[str], trick: list[tuple[int, str]], trump: str | None) -> list[str]:
    if not trick:
        return list(hand)
    led_suit = _eff_suit(trick[0][1], trump)
    follow = [c for c in hand if _eff_suit(c, trump) == led_suit]
    return follow if follow else list(hand)


def _eval_trump_strength(hand: list[str], trump: str) -> int:
    score = 0
    for c in hand:
        r, s = c[:-1], c[-1]
        if trump != "NT":
            if r == "J" and s == trump:
                score += 9
            elif r == "J" and s == SAME_COLOR[trump]:
                score += 7
            elif s == trump:
                score += 4 if r in ("A", "K") else 3
            elif r == "A":
                score += 3
        else:
            if r == "A":
                score += 5
            elif r == "K":
                score += 3
    return score


def _ai_play_card(seat: int, hand: list[str], trick: list[tuple[int, str]], trump: str | None) -> str:
    legal = _legal_cards(hand, trick, trump)
    if len(legal) == 1:
        return legal[0]
    if st.session_state.eu_diff == "Easy":
        return random.choice(legal)

    if not trick:
        # Lead Right Bower or off-suit Ace
        for c in legal:
            if trump and trump != "NT" and c == f"J{trump}":
                return c
        off_aces = [c for c in legal if c.startswith("A") and _eff_suit(c, trump) != trump]
        if off_aces:
            return off_aces[0]
        return max(legal, key=lambda c: _card_power(c, trump, _eff_suit(c, trump)))

    led_suit = _eff_suit(trick[0][1], trump)
    partner = (seat + 2) % 4
    cur_winner, cur_win_card = max(trick, key=lambda item: _card_power(item[1], trump, led_suit))
    cur_best = _card_power(cur_win_card, trump, led_suit)

    if cur_winner == partner and cur_best >= 28:
        return min(legal, key=lambda c: _card_power(c, trump, led_suit))

    beating = [c for c in legal if _card_power(c, trump, led_suit) > cur_best]
    if beating:
        return min(beating, key=lambda c: _card_power(c, trump, led_suit))
    return min(legal, key=lambda c: _card_power(c, trump, led_suit))


def _active_rules_list(rules: dict) -> list[str]:
    out = []
    if rules.get("stick_dealer"):
        out.append("Stick the Dealer")
    if rules.get("canadian_loner"):
        out.append("Canadian Loner")
    if rules.get("allow_no_trump"):
        out.append("Allow No Trump")
    if rules.get("farmers_redeal"):
        out.append("Farmer's Hand Redeal")
    if rules.get("quick_5"):
        out.append("5-Pt Quick Game")
    return out


def _active_seats() -> list[int]:
    alone = st.session_state.eu_alone_seat
    if alone is None:
        return [0, 1, 2, 3]
    sit_out = (alone + 2) % 4
    return [s for s in range(4) if s != sit_out]


def _next_active_seat(seat: int) -> int:
    active = set(_active_seats())
    nxt = (seat + 1) % 4
    while nxt not in active:
        nxt = (nxt + 1) % 4
    return nxt


def _deal_euchre_hand() -> None:
    rules = st.session_state.eu_rules
    while True:
        deck = [r + s for s in SUITS for r in RANKS]
        random.shuffle(deck)
        hands = [_sort_hand(deck[i * 5 : (i + 1) * 5]) for i in range(4)]
        if rules.get("farmers_redeal") and any(_is_farmers_hand(h) for h in hands):
            continue
        break

    st.session_state.eu_hands = hands
    st.session_state.eu_kitty = deck[20:]
    st.session_state.eu_upcard = deck[20]
    st.session_state.eu_trump = None
    st.session_state.eu_maker_team = None
    st.session_state.eu_alone_seat = None
    st.session_state.eu_tricks_won = [0, 0]
    st.session_state.eu_trick = []
    st.session_state.eu_last_trick = []
    st.session_state.eu_trick_no = 0
    st.session_state.eu_phase = "bid1"
    st.session_state.eu_bid_turn = (st.session_state.eu_dealer + 1) % 4
    st.session_state.eu_bid_log = []
    st.session_state.eu_hand_summary = ""
    _advance_ai_bidding()


def _commit_trump(caller: int, trump: str, go_alone: bool, picked_up_card: str | None = None) -> None:
    rules = st.session_state.eu_rules
    dealer = st.session_state.eu_dealer
    if picked_up_card and rules.get("canadian_loner") and caller == (dealer + 2) % 4:
        go_alone = True

    st.session_state.eu_trump = trump
    st.session_state.eu_maker_team = caller % 2
    st.session_state.eu_alone_seat = caller if go_alone else None

    if picked_up_card:
        d_hand = st.session_state.eu_hands[dealer]
        d_hand.append(picked_up_card)
        if dealer == 0:
            st.session_state.eu_hands[0] = _sort_hand(d_hand, trump)
            st.session_state.eu_phase = "dealer_discard"
            return
        # AI dealer drops weakest card
        worst = min(d_hand, key=lambda c: _card_power(c, trump, trump))
        d_hand.remove(worst)

    for s in range(4):
        st.session_state.eu_hands[s] = _sort_hand(st.session_state.eu_hands[s], trump)
    st.session_state.eu_phase = "play"
    st.session_state.eu_turn = _next_active_seat(dealer)
    _advance_ai_play()


def _advance_ai_bidding() -> None:
    rules = st.session_state.eu_rules
    dealer = st.session_state.eu_dealer
    names = ["You", "West", "North", "East"]

    while st.session_state.eu_phase in ("bid1", "bid2") and st.session_state.eu_bid_turn != 0:
        seat = st.session_state.eu_bid_turn
        hand = st.session_state.eu_hands[seat]

        if st.session_state.eu_phase == "bid1":
            up_suit = st.session_state.eu_upcard[-1]
            strength = _eval_trump_strength(hand, up_suit)
            if strength >= 15:
                alone = strength >= 22
                st.session_state.eu_bid_log.append(f"{names[seat]} ordered up {SUIT_NAME[up_suit]}{' (Alone)' if alone else ''}.")
                _commit_trump(seat, up_suit, alone, st.session_state.eu_upcard)
                return
            st.session_state.eu_bid_log.append(f"{names[seat]} passed.")
            if seat == dealer:
                st.session_state.eu_phase = "bid2"
                st.session_state.eu_bid_turn = (dealer + 1) % 4
            else:
                st.session_state.eu_bid_turn = (seat + 1) % 4

        elif st.session_state.eu_phase == "bid2":
            up_suit = st.session_state.eu_upcard[-1]
            candidates = [s for s in SUITS if s != up_suit]
            if rules.get("allow_no_trump"):
                candidates.append("NT")
            best_s = max(candidates, key=lambda s: _eval_trump_strength(hand, s))
            best_sc = _eval_trump_strength(hand, best_s)
            forced = (seat == dealer) and rules.get("stick_dealer")

            if best_sc >= 15 or forced:
                alone = best_sc >= 22
                tag = " (Stuck!)" if (forced and best_sc < 15) else ""
                st.session_state.eu_bid_log.append(f"{names[seat]} called {SUIT_NAME[best_s]}{tag}{' (Alone)' if alone else ''}.")
                _commit_trump(seat, best_s, alone, None)
                return

            st.session_state.eu_bid_log.append(f"{names[seat]} passed.")
            if seat == dealer:
                # Everyone passed -> redeal
                st.session_state.eu_dealer = (dealer + 1) % 4
                _deal_euchre_hand()
                return
            st.session_state.eu_bid_turn = (seat + 1) % 4


def _resolve_trick() -> None:
    trump = st.session_state.eu_trump
    trick = st.session_state.eu_trick
    led_suit = _eff_suit(trick[0][1], trump)
    win_seat, _ = max(trick, key=lambda item: _card_power(item[1], trump, led_suit))
    st.session_state.eu_tricks_won[win_seat % 2] += 1
    st.session_state.eu_last_trick = list(trick)
    st.session_state.eu_trick = []
    st.session_state.eu_trick_no += 1

    if st.session_state.eu_trick_no >= 5:
        _score_euchre_hand()
    else:
        st.session_state.eu_turn = win_seat
        _advance_ai_play()


def _score_euchre_hand() -> None:
    maker = st.session_state.eu_maker_team
    defender = 1 - maker
    maker_tricks = st.session_state.eu_tricks_won[maker]
    alone = st.session_state.eu_alone_seat is not None
    team_lbl = "Your Team" if maker == 0 else "Opponents"

    if maker_tricks >= 3:
        if maker_tricks == 5:
            pts = 4 if alone else 2
            note = f"{team_lbl} swept all 5 tricks ({'Loner March' if alone else 'March'}: +{pts} pts)!"
        else:
            pts = 1
            note = f"{team_lbl} made contract ({maker_tricks}/5 tricks: +1 pt)."
        st.session_state.eu_scores[maker] += pts
    else:
        st.session_state.eu_scores[defender] += 2
        note = f"EUCHRED! {team_lbl} took only {maker_tricks}/5 tricks (+2 pts to defenders)."

    st.session_state.eu_hand_summary = note
    target = 5 if st.session_state.eu_rules.get("quick_5") else 10
    if max(st.session_state.eu_scores) >= target:
        st.session_state.eu_phase = "match_over"
        st.session_state.eu_result = "Win" if st.session_state.eu_scores[0] >= target else "Loss"
    else:
        st.session_state.eu_phase = "hand_over"


def _advance_ai_play() -> None:
    active_count = len(_active_seats())
    trump = st.session_state.eu_trump
    while st.session_state.eu_phase == "play" and st.session_state.eu_turn != 0:
        seat = st.session_state.eu_turn
        hand = st.session_state.eu_hands[seat]
        card = _ai_play_card(seat, hand, st.session_state.eu_trick, trump)
        hand.remove(card)
        st.session_state.eu_trick.append((seat, card))
        if len(st.session_state.eu_trick) == active_count:
            _resolve_trick()
            break
        st.session_state.eu_turn = _next_active_seat(seat)


def _init_euchre_state() -> None:
    if "eu_scores" not in st.session_state:
        st.session_state.eu_diff = "Medium"
        st.session_state.eu_rules = {
            "stick_dealer": True,
            "canadian_loner": False,
            "allow_no_trump": False,
            "farmers_redeal": False,
            "quick_5": False,
        }
        st.session_state.eu_scores = [0, 0]
        st.session_state.eu_dealer = 3
        st.session_state.eu_hand_num = 0
        st.session_state.eu_result = None
        st.session_state.eu_saved = False
        _deal_euchre_hand()


def render_euchre_game() -> None:
    _init_euchre_state()
    rules = st.session_state.eu_rules

    with st.expander("⚙️ House Rules & Alternate Variants (toggle before starting a new match)", expanded=False):
        r1, r2, r3 = st.columns(3)
        with r1:
            v_stick = st.checkbox("Stick the Dealer", value=rules["stick_dealer"], help="Dealer must call trump if everyone passes in Round 2.", key="eu_r_st")
            v_can = st.checkbox("Canadian Loner", value=rules["canadian_loner"], help="Ordering up your partner as dealer forces you to go alone.", key="eu_r_can")
        with r2:
            v_nt = st.checkbox("Allow No Trump", value=rules["allow_no_trump"], help="Allows calling 'No Trump' (Aces high, no bowers) in Round 2.", key="eu_r_nt")
            v_farm = st.checkbox("Farmer's Hand Redeal", value=rules["farmers_redeal"], help="Auto-redeal if someone gets four 9s/10s.", key="eu_r_fm")
        with r3:
            v_5 = st.checkbox("5-Point Quick Game", value=rules["quick_5"], help="First team to 5 points wins instead of 10.", key="eu_r_5")

    c1, c2 = st.columns([1.4, 1.1])
    with c1:
        pick_diff = st.selectbox("AI Difficulty", ["Easy", "Medium", "Hard"], index=["Easy", "Medium", "Hard"].index(st.session_state.eu_diff), key="eu_cfg_diff")
    with c2:
        st.write("")
        st.write("")
        if st.button("New Match (Apply Rules)", type="primary", use_container_width=True, key="eu_new_match"):
            st.session_state.eu_diff = pick_diff
            st.session_state.eu_rules = {
                "stick_dealer": v_stick,
                "canadian_loner": v_can,
                "allow_no_trump": v_nt,
                "farmers_redeal": v_farm,
                "quick_5": v_5,
            }
            st.session_state.eu_scores = [0, 0]
            st.session_state.eu_dealer = 3
            st.session_state.eu_hand_num = 0
            st.session_state.eu_result = None
            st.session_state.eu_saved = False
            _deal_euchre_hand()
            st.rerun()

    active_variants = _active_rules_list(rules)
    target_pts = 5 if rules.get("quick_5") else 10
    seat_names = ["You (South)", "West AI", "North (Partner)", "East AI"]
    dealer_name = seat_names[st.session_state.eu_dealer]
    trump_lbl = SUIT_NAME.get(st.session_state.eu_trump or "", "Not Set")
    st.caption(
        f"First to **{target_pts}** pts • Dealer: **{dealer_name}** • Trump: **{trump_lbl}** • "
        f"Active rules: **{', '.join(active_variants) if active_variants else 'Standard'}**"
    )

    s1, s2 = st.columns(2)
    with s1:
        st.markdown(
            f'<div class="card"><div class="card-label">Your Team (You + North)</div>'
            f'<div class="card-val">{st.session_state.eu_scores[0]} / {target_pts} pts</div>'
            f'<div style="font-size:0.8rem;color:#9BA7B4;">Tricks this hand: {st.session_state.eu_tricks_won[0]}</div></div>',
            unsafe_allow_html=True,
        )
    with s2:
        st.markdown(
            f'<div class="card-slate"><div class="card-label">Opponents (West + East)</div>'
            f'<div class="card-val-light">{st.session_state.eu_scores[1]} / {target_pts} pts</div>'
            f'<div style="font-size:0.8rem;color:#9BA7B4;">Tricks this hand: {st.session_state.eu_tricks_won[1]}</div></div>',
            unsafe_allow_html=True,
        )

    phase = st.session_state.eu_phase
    my_hand = st.session_state.eu_hands[0]

    if st.session_state.eu_bid_log:
        st.caption("Bidding: " + " → ".join(st.session_state.eu_bid_log))

    # --- BIDDING ROUND 1 ---
    if phase == "bid1":
        up = st.session_state.eu_upcard
        up_suit = up[-1]
        st.info(f"**Round 1 Bidding** — Turn-up card: **{_card_str(up)}** ({SUIT_NAME[up_suit]})")
        st.markdown("**Your Hand:** " + "  |  ".join(_card_str(c) for c in my_hand))

        forced_alone = rules.get("canadian_loner") and st.session_state.eu_dealer == 2
        go_alone = st.checkbox(
            "Go Alone (Partner sits out; 4 pts on sweep)" + (" — required by Canadian Loner!" if forced_alone else ""),
            value=forced_alone,
            disabled=forced_alone,
            key="eu_b1_alone",
        )
        b1, b2 = st.columns(2)
        with b1:
            if st.button(f"Order Up {SUIT_NAME[up_suit]}", type="primary", use_container_width=True, key="eu_b1_order"):
                st.session_state.eu_bid_log.append(f"You ordered up {SUIT_NAME[up_suit]}.")
                _commit_trump(0, up_suit, go_alone, up)
                st.rerun()
        with b2:
            if st.button("Pass", use_container_width=True, key="eu_b1_pass"):
                st.session_state.eu_bid_log.append("You passed.")
                if st.session_state.eu_dealer == 0:
                    st.session_state.eu_phase = "bid2"
                    st.session_state.eu_bid_turn = 1
                else:
                    st.session_state.eu_bid_turn = 1
                _advance_ai_bidding()
                st.rerun()
        return

    # --- BIDDING ROUND 2 ---
    if phase == "bid2":
        up_suit = st.session_state.eu_upcard[-1]
        choices = [s for s in SUITS if s != up_suit]
        if rules.get("allow_no_trump"):
            choices.append("NT")
        stuck = (st.session_state.eu_dealer == 0) and rules.get("stick_dealer")

        st.info(f"**Round 2 Bidding** — {_card_str(st.session_state.eu_upcard)} was turned down." + (" (**You are stuck as dealer!**)" if stuck else ""))
        st.markdown("**Your Hand:** " + "  |  ".join(_card_str(c) for c in my_hand))

        sel_suit = st.selectbox("Choose Trump", choices, format_func=lambda s: SUIT_NAME[s], key="eu_b2_suit")
        go_alone2 = st.checkbox("Go Alone", key="eu_b2_alone")
        b1, b2 = st.columns(2)
        with b1:
            if st.button(f"Call {SUIT_NAME[sel_suit]}", type="primary", use_container_width=True, key="eu_b2_call"):
                st.session_state.eu_bid_log.append(f"You called {SUIT_NAME[sel_suit]}.")
                _commit_trump(0, sel_suit, go_alone2, None)
                st.rerun()
        with b2:
            if st.button("Pass", disabled=stuck, use_container_width=True, key="eu_b2_pass"):
                st.session_state.eu_bid_log.append("You passed.")
                if st.session_state.eu_dealer == 0:
                    st.session_state.eu_dealer = (st.session_state.eu_dealer + 1) % 4
                    _deal_euchre_hand()
                else:
                    st.session_state.eu_bid_turn = 1
                    _advance_ai_bidding()
                st.rerun()
        return

    # --- DEALER DISCARD ---
    if phase == "dealer_discard":
        st.warning("You picked up the turn-up card as Dealer — click one card to discard:")
        cols = st.columns(6)
        for idx, card in enumerate(my_hand):
            with cols[idx % 6]:
                if st.button(f"Drop {_card_str(card)}", key=f"eu_drop_{card}", use_container_width=True):
                    my_hand.remove(card)
                    for s in range(4):
                        st.session_state.eu_hands[s] = _sort_hand(st.session_state.eu_hands[s], st.session_state.eu_trump)
                    st.session_state.eu_phase = "play"
                    st.session_state.eu_turn = _next_active_seat(0)
                    _advance_ai_play()
                    st.rerun()
        return

    # --- TABLE / TRICK DISPLAY ---
    active_set = set(_active_seats())
    trick_map = {seat: _card_str(c) for seat, c in st.session_state.eu_trick}
    last_map = {seat: _card_str(c) for seat, c in st.session_state.eu_last_trick}
    t_cols = st.columns(4)
    for s in range(4):
        with t_cols[s]:
            if s not in active_set:
                disp = "Sitting Out"
            else:
                disp = trick_map.get(s, "—")
            st.markdown(
                f'<div class="card-slate" style="text-align:center;padding:10px;">'
                f'<div class="card-label">{html.escape(seat_names[s])}</div>'
                f'<div style="font-size:1.25rem;font-weight:700;color:#F3E5AB;">{html.escape(disp)}</div>'
                f'<div style="font-size:0.74rem;color:#9BA7B4;">Last: {html.escape(last_map.get(s, "—"))}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

    if phase == "play":
        st.caption(f"Trick **{st.session_state.eu_trick_no + 1} / 5**")
        legal = set(_legal_cards(my_hand, st.session_state.eu_trick, st.session_state.eu_trump))
        st.markdown("#### Your Hand")
        cols = st.columns(5)
        for idx, card in enumerate(my_hand):
            ok = card in legal
            with cols[idx % 5]:
                if st.button(_card_str(card), key=f"eu_play_{st.session_state.eu_trick_no}_{card}", disabled=not ok, use_container_width=True):
                    my_hand.remove(card)
                    st.session_state.eu_trick.append((0, card))
                    if len(st.session_state.eu_trick) == len(_active_seats()):
                        _resolve_trick()
                    else:
                        st.session_state.eu_turn = _next_active_seat(0)
                        _advance_ai_play()
                    st.rerun()

    elif phase == "hand_over":
        st.success(st.session_state.eu_hand_summary)
        if st.button("Deal Next Hand", type="primary", use_container_width=True, key="eu_next_hand"):
            st.session_state.eu_hand_num += 1
            st.session_state.eu_dealer = (st.session_state.eu_dealer + 1) % 4
            _deal_euchre_hand()
            st.rerun()

    elif phase == "match_over":
        st.success(st.session_state.eu_hand_summary)
        res = st.session_state.eu_result
        score_line = f"Us {st.session_state.eu_scores[0]} – Them {st.session_state.eu_scores[1]}"
        if res == "Win":
            st.success(f"**Match Over — Your Team Wins!** ({score_line})")
        else:
            st.error(f"**Match Over — Opponents Win.** ({score_line})")

        if st.session_state.eu_saved:
            st.info("Match saved to `Game_History`.")
        else:
            with st.form("eu_save_form"):
                blunder = st.text_input("Key Blunder (optional)", key="eu_blunder")
                lesson = st.text_input("Lesson / Takeaway (optional)", key="eu_lesson")
                if st.form_submit_button("Save Match to Game_History", type="primary", use_container_width=True):
                    rules_meta = ", ".join(active_variants) if active_variants else "Standard"
                    if append_row(
                        "Game_History",
                        {
                            "ID": make_id("GM"),
                            "Date": today_iso(),
                            "Game": "Euchre",
                            "Difficulty": st.session_state.eu_diff,
                            "Result": res,
                            "Score_Or_Moves": score_line,
                            "Key_Blunder": blunder.strip(),
                            "Lesson": lesson.strip(),
                            "PGN_Or_Meta": f"Rules: {rules_meta} | Hands: {st.session_state.eu_hand_num + 1}",
                        },
                    ):
                        st.session_state.eu_saved = True
                        st.toast("Euchre match saved!")
                        st.rerun()
