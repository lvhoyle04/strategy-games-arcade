import random
import streamlit as st

from data_store import append_row, make_id, today_iso
from ui_kit import (
    render_action_toolbar,
    render_card_html,
    render_felt_table,
    render_hand_fan,
    render_practice_hands,
)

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
            return 100
        if r == "J" and s == SAME_COLOR[trump]:
            return 99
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
    return sum(1 for c in hand if c[:-1] in ("9", "10")) >= 4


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
    st.session_state.eu_trick_log = []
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
                st.session_state.eu_dealer = (dealer + 1) % 4
                _deal_euchre_hand()
                return
            st.session_state.eu_bid_turn = (seat + 1) % 4


def _resolve_trick() -> None:
    trump = st.session_state.eu_trump
    trump_lbl = SUIT_NAME.get(trump or "", "Not Set")
    trick = st.session_state.eu_trick
    led_suit = _eff_suit(trick[0][1], trump)
    win_seat, _ = max(trick, key=lambda item: _card_power(item[1], trump, led_suit))
    st.session_state.eu_tricks_won[win_seat % 2] += 1
    st.session_state.eu_trick_log.append({
        "trick_no": st.session_state.eu_trick_no + 1,
        "winner": win_seat,
        "cards": dict(trick),
        "extra": f"Trump: {trump_lbl}",
    })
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


def _reset_euchre(diff: str | None = None, new_rules: dict | None = None) -> None:
    if diff is not None:
        st.session_state.eu_diff = diff
    if new_rules is not None:
        st.session_state.eu_rules = new_rules
    st.session_state.eu_scores = [0, 0]
    st.session_state.eu_dealer = 3
    st.session_state.eu_hand_num = 0
    st.session_state.eu_result = None
    st.session_state.eu_saved = False
    st.session_state.eu_show_save = False
    _deal_euchre_hand()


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
        _reset_euchre()


def render_euchre_game() -> None:
    _init_euchre_state()
    rules = st.session_state.eu_rules
    active_variants = _active_rules_list(rules)
    phase = st.session_state.eu_phase
    target_pts = 5 if rules.get("quick_5") else 10

    with st.expander("⚙️ House Rules & Alternate Variants (toggle before starting a new match)", expanded=False):
        r1, r2, r3 = st.columns(3)
        with r1:
            v_stick = st.checkbox("Stick the Dealer", value=rules["stick_dealer"], key="eu_r_st")
            v_can = st.checkbox("Canadian Loner", value=rules["canadian_loner"], key="eu_r_can")
        with r2:
            v_nt = st.checkbox("Allow No Trump", value=rules["allow_no_trump"], key="eu_r_nt")
            v_farm = st.checkbox("Farmer's Hand Redeal", value=rules["farmers_redeal"], key="eu_r_fm")
        with r3:
            v_5 = st.checkbox("5-Point Quick Game", value=rules["quick_5"], key="eu_r_5")

    c1, c2 = st.columns([1.4, 1.1])
    with c1:
        pick_diff = st.selectbox("AI Difficulty", ["Easy", "Medium", "Hard"], index=["Easy", "Medium", "Hard"].index(st.session_state.eu_diff), key="eu_cfg_diff")
    with c2:
        st.write("")
        st.write("")
        if st.button("New Match (Apply Rules)", type="primary", use_container_width=True, key="eu_new_match"):
            _reset_euchre(pick_diff, {
                "stick_dealer": v_stick,
                "canadian_loner": v_can,
                "allow_no_trump": v_nt,
                "farmers_redeal": v_farm,
                "quick_5": v_5,
            })
            st.rerun()

    discard_clicked, save_early_clicked = render_action_toolbar("eu")
    if discard_clicked:
        _reset_euchre()
        st.toast("Euchre match discarded & redealt.")
        st.rerun()
    if save_early_clicked:
        st.session_state.eu_show_save = True

    seat_names = ["You (South)", "West AI", "North (Partner)", "East AI"]
    trump_lbl = SUIT_NAME.get(st.session_state.eu_trump or "", "Not Set")
    us_s, them_s = st.session_state.eu_scores
    st.caption(
        f"First to **{target_pts}** pts • Dealer: **{seat_names[st.session_state.eu_dealer]}** • "
        f"Trump: **{trump_lbl}** • Active rules: **{', '.join(active_variants) if active_variants else 'Standard'}**"
    )

    s1, s2 = st.columns(2)
    with s1:
        st.markdown(
            f'<div class="card" style="padding:10px 14px;">'
            f'<div class="card-label">Your Team (You + North)</div>'
            f'<div class="card-val">{us_s} / {target_pts} pts '
            f'<span style="font-size:0.85rem;color:#9BA7B4;">• Tricks: {st.session_state.eu_tricks_won[0]}</span></div></div>',
            unsafe_allow_html=True,
        )
    with s2:
        st.markdown(
            f'<div class="card-slate" style="padding:10px 14px;">'
            f'<div class="card-label">Opponents (West + East)</div>'
            f'<div class="card-val-light">{them_s} / {target_pts} pts '
            f'<span style="font-size:0.85rem;color:#9BA7B4;">• Tricks: {st.session_state.eu_tricks_won[1]}</span></div></div>',
            unsafe_allow_html=True,
        )

    active_set = set(_active_seats())
    scores_txt = [f"{us_s}/{target_pts}", f"{them_s}/{target_pts}", f"{us_s}/{target_pts}", f"{them_s}/{target_pts}"]
    metas = [
        ("Sitting Out" if s not in active_set else ("Partner" if s == 2 else "Seat"))
        + (" • Dealer" if s == st.session_state.eu_dealer else "")
        for s in range(4)
    ]
    counts = [0 if s not in active_set else len(st.session_state.eu_hands[s]) for s in range(4)]
    trick_map = {seat: card for seat, card in st.session_state.eu_trick}
    center_lbl = (
        f"BIDDING • UP: {_card_str(st.session_state.eu_upcard)}"
        if phase == "bid1"
        else ("BIDDING RD 2" if phase == "bid2" else f"TRICK {st.session_state.eu_trick_no + 1}/5 • {trump_lbl.upper()}")
    )
    show_all = st.toggle("Show All Dealt Rounds on Felt", value=False, key="eu_all_rounds")
    render_felt_table(
        seat_names=seat_names,
        seat_scores=scores_txt,
        seat_metas=metas,
        card_counts=counts,
        trick_map=trick_map,
        center_label=center_lbl,
        active_seat=st.session_state.eu_turn if phase == "play" else (0 if phase in ("bid1", "bid2", "dealer_discard") else None),
        rounds_spread=st.session_state.get("eu_trick_log", []),
        show_all_rounds=show_all,
    )

    render_practice_hands(st.session_state.eu_hands, seat_names, "eu")

    if st.session_state.eu_bid_log:
        st.caption("Bidding: " + " → ".join(st.session_state.eu_bid_log))

    my_hand = st.session_state.eu_hands[0]

    if phase == "bid1":
        up = st.session_state.eu_upcard
        up_suit = up[-1]
        u_col, h_col = st.columns([0.8, 3.2])
        with u_col:
            st.markdown(f"<div style='text-align:center;'><div class='card-label'>Turn-Up Card</div>{render_card_html(up)}</div>", unsafe_allow_html=True)
        with h_col:
            st.markdown("<div class='card-label'>Your Hand</div>", unsafe_allow_html=True)
            render_hand_fan(my_hand)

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
                st.session_state.eu_phase = "bid2" if st.session_state.eu_dealer == 0 else "bid1"
                st.session_state.eu_bid_turn = 1
                _advance_ai_bidding()
                st.rerun()

    elif phase == "bid2":
        up_suit = st.session_state.eu_upcard[-1]
        choices = [s for s in SUITS if s != up_suit]
        if rules.get("allow_no_trump"):
            choices.append("NT")
        stuck = (st.session_state.eu_dealer == 0) and rules.get("stick_dealer")

        st.info(f"**Round 2 Bidding** — {_card_str(st.session_state.eu_upcard)} was turned down." + (" (**You are stuck as dealer!**)" if stuck else ""))
        render_hand_fan(my_hand)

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

    elif phase == "dealer_discard":
        st.warning("You picked up the turn-up card as Dealer — choose one card to discard:")
        render_hand_fan(my_hand)
        cols = st.columns(len(my_hand))
        for idx, card in enumerate(my_hand):
            with cols[idx]:
                if st.button(f"Drop {_card_str(card)}", key=f"eu_drop_{card}", use_container_width=True):
                    my_hand.remove(card)
                    for s in range(4):
                        st.session_state.eu_hands[s] = _sort_hand(st.session_state.eu_hands[s], st.session_state.eu_trump)
                    st.session_state.eu_phase = "play"
                    st.session_state.eu_turn = _next_active_seat(0)
                    _advance_ai_play()
                    st.rerun()

    elif phase == "play":
        legal = set(_legal_cards(my_hand, st.session_state.eu_trick, st.session_state.eu_trump))
        st.markdown("#### Your Hand")
        render_hand_fan(my_hand, legal=legal)
        cols = st.columns(len(my_hand) or 1)
        for idx, card in enumerate(my_hand):
            ok = card in legal
            with cols[idx]:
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
            _deal_euchre_hand()
            st.rerun()

    elif phase == "match_over":
        st.success(st.session_state.eu_hand_summary)
        score_line = f"Us {st.session_state.eu_scores[0]} – Them {st.session_state.eu_scores[1]}"
        if st.session_state.eu_result == "Win":
            st.success(f"**Match Over — Your Team Wins!** ({score_line})")
        else:
            st.error(f"**Match Over — Opponents Win.** ({score_line})")
        st.session_state.eu_show_save = True

    if st.session_state.get("eu_show_save"):
        st.divider()
        if st.session_state.eu_saved:
            st.success("Match saved to `Game_History`.")
        else:
            score_line = f"Us {st.session_state.eu_scores[0]} – Them {st.session_state.eu_scores[1]}"
            res_val = st.session_state.eu_result if phase == "match_over" else "Completed"
            with st.form("eu_save_form"):
                st.caption(f"Saving to `Game_History` as **{res_val}** ({score_line})")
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
                            "Result": res_val,
                            "Score_Or_Moves": score_line,
                            "Key_Blunder": blunder.strip(),
                            "Lesson": lesson.strip(),
                            "PGN_Or_Meta": f"Rules: {rules_meta} | Hands: {st.session_state.eu_hand_num + 1}",
                        },
                    ):
                        st.session_state.eu_saved = True
                        st.toast("Euchre match saved for analysis!")
                        st.rerun()
