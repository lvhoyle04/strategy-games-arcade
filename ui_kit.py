import html
import streamlit as st

STUDY_CSS = """
<style>
    .stApp {
        background: radial-gradient(circle at top right, #141923 0%, #0D1117 60%, #090C10 100%);
        color: #E6EDF3;
    }
    h1, h2, h3 {
        letter-spacing: 0.02em;
    }
    .hub-title {
        font-size: 1.9rem;
        font-weight: 800;
        color: #F3E5AB;
        margin-bottom: 0.15rem;
    }
    .hub-sub {
        color: #9BA7B4;
        font-size: 0.9rem;
        margin-bottom: 1rem;
    }
    .card {
        background: rgba(22, 27, 34, 0.92);
        border: 1px solid rgba(212, 175, 55, 0.28);
        border-radius: 12px;
        padding: 14px 16px;
        margin-bottom: 10px;
    }
    .card-slate {
        background: rgba(22, 27, 34, 0.92);
        border: 1px solid rgba(148, 163, 184, 0.24);
        border-radius: 12px;
        padding: 14px 16px;
        margin-bottom: 10px;
    }
    .card-label {
        font-size: 0.72rem;
        text-transform: uppercase;
        letter-spacing: 0.09em;
        color: #9BA7B4;
        margin-bottom: 4px;
    }
    .card-val {
        font-size: 1.45rem;
        font-weight: 700;
        color: #F3E5AB;
    }
    .card-val-light {
        font-size: 1.45rem;
        font-weight: 700;
        color: #F8FAFC;
    }
    .stTabs [data-baseweb="tab"] {
        background-color: #161B22;
        border: 1px solid rgba(148, 163, 184, 0.2);
        border-radius: 8px 8px 0 0;
        padding: 8px 14px;
        color: #C9D1D9;
    }
    .stTabs [aria-selected="true"] {
        border-color: #D4AF37 !important;
        color: #F3E5AB !important;
    }

    /* ==========================================
       POKER-STYLE FELT CARD TABLE
       ========================================== */
    .felt-table {
        background: radial-gradient(ellipse at center, #1E6B45 0%, #145335 58%, #0C3522 100%);
        border: 8px solid #3B281B;
        box-shadow:
            0 0 0 2px rgba(212, 175, 55, 0.55),
            inset 0 0 42px rgba(0, 0, 0, 0.48),
            0 14px 32px rgba(0, 0, 0, 0.55);
        border-radius: 140px;
        padding: 20px 26px;
        margin: 10px auto 16px auto;
        max-width: 860px;
        display: grid;
        grid-template-rows: auto auto auto auto;
        grid-template-columns: 1fr 1.35fr 1fr;
        gap: 12px;
        align-items: center;
    }
    .seat-box {
        background: rgba(13, 17, 23, 0.76);
        border: 1px solid rgba(212, 175, 55, 0.32);
        border-radius: 12px;
        padding: 8px 12px;
        text-align: center;
    }
    .seat-box.active-turn {
        border-color: #FACC15;
        box-shadow: 0 0 12px rgba(250, 204, 21, 0.45);
    }
    .seat-name {
        font-size: 0.74rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #F3E5AB;
    }
    .seat-meta {
        font-size: 0.74rem;
        color: #CBD5E1;
        margin-top: 2px;
    }
    .table-center {
        background: rgba(10, 38, 25, 0.65);
        border: 1px dashed rgba(243, 229, 171, 0.35);
        border-radius: 22px;
        padding: 12px;
        min-height: 162px;
        display: grid;
        grid-template-rows: auto auto auto;
        grid-template-columns: 1fr 1fr 1fr;
        align-items: center;
        justify-items: center;
        gap: 6px;
    }
    .center-badge {
        grid-column: 2;
        grid-row: 2;
        font-size: 0.7rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #F3E5AB;
        background: rgba(13, 17, 23, 0.72);
        border: 1px solid rgba(212, 175, 55, 0.38);
        border-radius: 999px;
        padding: 3px 10px;
        white-space: nowrap;
    }

    /* Playing cards */
    .pcard {
        display: inline-flex;
        flex-direction: column;
        justify-content: space-between;
        width: 58px;
        height: 82px;
        background: linear-gradient(160deg, #FFFFFF 0%, #F1F5F9 100%);
        border: 1px solid #94A3B8;
        border-radius: 8px;
        padding: 4px 6px;
        box-shadow: 0 4px 10px rgba(0, 0, 0, 0.42);
        font-family: "Georgia", serif;
        user-select: none;
        box-sizing: border-box;
    }
    .pcard-red { color: #C81E1E; }
    .pcard-black { color: #0F172A; }
    .pcard-joker {
        color: #7C3AED;
        background: linear-gradient(160deg, #FAF5FF 0%, #EDE9FE 100%);
        border-color: #8B5CF6;
    }
    .pcard-top {
        font-size: 0.78rem;
        font-weight: 800;
        line-height: 1;
        text-align: left;
    }
    .pcard-mid {
        font-size: 1.5rem;
        line-height: 1;
        text-align: center;
    }
    .pcard-bot {
        font-size: 0.72rem;
        font-weight: 800;
        line-height: 1;
        text-align: right;
        transform: rotate(180deg);
    }
    .pcard-slot {
        width: 58px;
        height: 82px;
        border-radius: 8px;
        border: 1.5px dashed rgba(243, 229, 171, 0.25);
        background: rgba(0, 0, 0, 0.16);
    }
    .pcard-back {
        display: inline-block;
        width: 24px;
        height: 34px;
        border-radius: 4px;
        margin: 0 -7px;
        border: 1.5px solid #F8FAFC;
        background: repeating-linear-gradient(
            45deg,
            #1E3A8A,
            #1E3A8A 3px,
            #1D4ED8 3px,
            #1D4ED8 6px
        );
        box-shadow: 0 2px 4px rgba(0, 0, 0, 0.4);
    }
    .hand-strip {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
        justify-content: center;
        padding: 10px 8px;
        background: rgba(13, 17, 23, 0.55);
        border: 1px solid rgba(212, 175, 55, 0.22);
        border-radius: 12px;
        margin-bottom: 10px;
    }
    .pcard-dim {
        opacity: 0.36;
        filter: grayscale(40%);
    }
    .pcard-sel {
        transform: translateY(-6px);
        box-shadow: 0 0 0 2.5px #FACC15, 0 8px 16px rgba(0, 0, 0, 0.55);
    }
</style>
"""

_SUIT_SYM = {"S": "♠", "H": "♥", "D": "♦", "C": "♣"}


def inject_theme() -> None:
    st.markdown(STUDY_CSS, unsafe_allow_html=True)


def kpi_card(label: str, value: str, sub: str = "", gold: bool = True) -> None:
    cls = "card" if gold else "card-slate"
    v_cls = "card-val" if gold else "card-val-light"
    sub_html = f'<div style="font-size:0.8rem;color:#9BA7B4;margin-top:3px;">{sub}</div>' if sub else ""
    st.markdown(
        f'<div class="{cls}"><div class="card-label">{label}</div>'
        f'<div class="{v_cls}">{value}</div>{sub_html}</div>',
        unsafe_allow_html=True,
    )


def render_card_html(card: str | None, dimmed: bool = False, selected: bool = False) -> str:
    if not card:
        return '<div class="pcard-slot"></div>'
    extra = ""
    if dimmed:
        extra += " pcard-dim"
    if selected:
        extra += " pcard-sel"

    if card == "BJ":
        return (
            f'<div class="pcard pcard-joker{extra}">'
            '<div class="pcard-top">BIG</div>'
            '<div class="pcard-mid">🃏</div>'
            '<div class="pcard-bot">JKR</div></div>'
        )
    if card == "LJ":
        return (
            f'<div class="pcard pcard-joker{extra}">'
            '<div class="pcard-top">LTL</div>'
            '<div class="pcard-mid">🃏</div>'
            '<div class="pcard-bot">JKR</div></div>'
        )

    rank, suit = card[:-1], card[-1]
    sym = _SUIT_SYM.get(suit, "?")
    color_cls = "pcard-red" if suit in ("H", "D") else "pcard-black"
    return (
        f'<div class="pcard {color_cls}{extra}">'
        f'<div class="pcard-top">{html.escape(rank)}{sym}</div>'
        f'<div class="pcard-mid">{sym}</div>'
        f'<div class="pcard-bot">{html.escape(rank)}{sym}</div></div>'
    )


def render_card_mini(card: str | None, crown: bool = False) -> str:
    if not card:
        return '<div class="pcard-slot" style="width:38px;height:54px;border-radius:6px;"></div>'
    crown_html = '<div style="font-size:0.65rem;line-height:1;text-align:center;color:#FACC15;">👑</div>' if crown else ""
    if card in ("BJ", "LJ"):
        lbl = "BIG" if card == "BJ" else "LTL"
        return (
            f'<div style="display:inline-flex;flex-direction:column;align-items:center;">{crown_html}'
            f'<div class="pcard pcard-joker" style="width:38px;height:54px;padding:3px 4px;border-radius:6px;">'
            f'<div class="pcard-top" style="font-size:0.62rem;">{lbl}</div>'
            f'<div class="pcard-mid" style="font-size:1rem;">🃏</div>'
            f'<div class="pcard-bot" style="font-size:0.58rem;">JKR</div></div></div>'
        )
    rank, suit = card[:-1], card[-1]
    sym = _SUIT_SYM.get(suit, "?")
    color_cls = "pcard-red" if suit in ("H", "D") else "pcard-black"
    return (
        f'<div style="display:inline-flex;flex-direction:column;align-items:center;">{crown_html}'
        f'<div class="pcard {color_cls}" style="width:38px;height:54px;padding:3px 4px;border-radius:6px;">'
        f'<div class="pcard-top" style="font-size:0.64rem;">{html.escape(rank)}{sym}</div>'
        f'<div class="pcard-mid" style="font-size:1.05rem;">{sym}</div>'
        f'<div class="pcard-bot" style="font-size:0.6rem;">{html.escape(rank)}{sym}</div></div></div>'
    )


def _mini_backs(count: int) -> str:
    shown = min(max(count, 0), 7)
    if shown == 0:
        return ""
    backs = "".join('<span class="pcard-back"></span>' for _ in range(shown))
    return f'<div style="margin:6px auto 2px auto;padding-right:8px;">{backs}</div>'


def render_felt_table(
    seat_names: list[str],
    seat_scores: list[str],
    seat_metas: list[str],
    card_counts: list[int],
    trick_map: dict[int, str],
    center_label: str = "",
    active_seat: int | None = None,
    rounds_spread: list[dict] | None = None,
    show_all_rounds: bool = False,
) -> None:
    """Renders a 4-seat oval felt table with live per-seat scores and an on-felt round spread."""

    def seat_html(s: int) -> str:
        cls = "seat-box active-turn" if active_seat == s else "seat-box"
        backs = _mini_backs(card_counts[s]) if s != 0 else ""
        return (
            f'<div class="{cls}">'
            f'<div class="seat-name">{html.escape(seat_names[s])}</div>'
            f'<div style="font-size:1.05rem;font-weight:800;color:#F8FAFC;margin-top:2px;">{html.escape(seat_scores[s])}</div>'
            f'{backs}'
            f'<div class="seat-meta">{html.escape(seat_metas[s])}</div>'
            f'</div>'
        )

    c_n = render_card_html(trick_map.get(2))
    c_w = render_card_html(trick_map.get(1))
    c_e = render_card_html(trick_map.get(3))
    c_s = render_card_html(trick_map.get(0))
    badge = f'<div class="center-badge">{html.escape(center_label)}</div>' if center_label else ""

    spread_html = ""
    if rounds_spread:
        items = rounds_spread if show_all_rounds else rounds_spread[-3:]
        round_blocks = []
        for rnd in reversed(items):
            t_no = rnd.get("trick_no", "?")
            winner = rnd.get("winner", 0)
            cards_map = rnd.get("cards", {})
            extra = rnd.get("extra", "")
            mini_cards = "".join(
                f'<div style="display:inline-flex;flex-direction:column;align-items:center;gap:1px;">'
                f'{render_card_mini(cards_map.get(s), crown=(s == winner))}'
                f'<span style="font-size:0.62rem;color:#CBD5E1;">{html.escape(seat_names[s].split()[0])}</span>'
                f'</div>'
                for s in range(4)
            )
            round_blocks.append(
                f'<div style="background:rgba(13,17,23,0.68);border:1px solid rgba(243,229,171,0.24);'
                f'border-radius:10px;padding:6px 8px;min-width:178px;">'
                f'<div style="font-size:0.66rem;color:#F3E5AB;font-weight:700;margin-bottom:4px;">'
                f'R{t_no}{" • " + html.escape(extra) if extra else ""}</div>'
                f'<div style="display:flex;gap:4px;align-items:flex-end;">{mini_cards}</div>'
                f'</div>'
            )
        spread_html = (
            '<div style="grid-column:1 / -1;display:flex;gap:8px;overflow-x:auto;padding-top:8px;'
            'border-top:1px solid rgba(243,229,171,0.24);">'
            + "".join(round_blocks)
            + "</div>"
        )

    table_html = (
        '<div class="felt-table">'
        f'<div></div>{seat_html(2)}<div></div>'
        f'{seat_html(1)}'
        '<div class="table-center">'
        f'<div style="grid-column:2;grid-row:1;">{c_n}</div>'
        f'<div style="grid-column:1;grid-row:2;">{c_w}</div>'
        f'{badge}'
        f'<div style="grid-column:3;grid-row:2;">{c_e}</div>'
        f'<div style="grid-column:2;grid-row:3;">{c_s}</div>'
        '</div>'
        f'{seat_html(3)}'
        f'<div></div>{seat_html(0)}<div></div>'
        f'{spread_html}'
        '</div>'
    )
    st.markdown(table_html, unsafe_allow_html=True)


def render_hand_fan(cards: list[str], legal: set[str] | None = None, selected: set[str] | None = None) -> None:
    sel_set = selected or set()
    items = [
        render_card_html(c, dimmed=(legal is not None) and (c not in legal), selected=(c in sel_set))
        for c in cards
    ]
    st.markdown(f'<div class="hand-strip">{"".join(items)}</div>', unsafe_allow_html=True)


def render_practice_hands(hands: list[list[str]], seat_names: list[str], prefix: str) -> None:
    show = st.toggle("Practice Mode: Reveal AI Hands", value=False, key=f"{prefix}_reveal_hands")
    if not show:
        return
    for s in range(1, len(hands)):
        cards_html = "".join(render_card_html(c) for c in hands[s])
        st.markdown(
            f'<div style="margin-bottom:8px;"><div class="card-label">{html.escape(seat_names[s])}</div>'
            f'<div class="hand-strip" style="justify-content:flex-start;">{cards_html}</div></div>',
            unsafe_allow_html=True,
        )


def render_action_toolbar(prefix: str, can_discard: bool = True) -> tuple[bool, bool]:
    c1, c2 = st.columns(2)
    with c1:
        end_clicked = st.button(
            "🗑️ End & Discard Match",
            key=f"{prefix}_discard_btn",
            disabled=not can_discard,
            use_container_width=True,
        )
    with c2:
        save_clicked = st.button(
            "💾 Save Current Match for Analysis",
            key=f"{prefix}_save_early_btn",
            disabled=not can_discard,
            use_container_width=True,
        )
    return end_clicked, save_early_clicked
