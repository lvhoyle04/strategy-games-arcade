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
        max-width: 820px;
        display: grid;
        grid-template-rows: auto auto auto;
        grid-template-columns: 1fr 1.35fr 1fr;
        gap: 12px;
        align-items: center;
    }
    .seat-box {
        background: rgba(13, 17, 23, 0.72);
        border: 1px solid rgba(212, 175, 55, 0.3);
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
        background: rgba(10, 38, 25, 0.62);
        border: 1px dashed rgba(243, 229, 171, 0.32);
        border-radius: 22px;
        padding: 12px;
        min-height: 158px;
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
        background: rgba(13, 17, 23, 0.65);
        border: 1px solid rgba(212, 175, 55, 0.35);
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
    .pcard-btn-wrap {
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 4px;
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


def _mini_backs(count: int) -> str:
    shown = min(max(count, 0), 7)
    if shown == 0:
        return ""
    backs = "".join('<span class="pcard-back"></span>' for _ in range(shown))
    return f'<div style="margin:6px auto 2px auto;padding-right:8px;">{backs}</div>'


def render_felt_table(
    seat_names: list[str],
    seat_metas: list[str],
    card_counts: list[int],
    trick_map: dict[int, str],
    center_label: str = "",
    active_seat: int | None = None,
) -> None:
    """Renders a 4-seat oval felt table (0=South/You, 1=West, 2=North, 3=East)."""

    def seat_html(s: int) -> str:
        cls = "seat-box active-turn" if active_seat == s else "seat-box"
        backs = _mini_backs(card_counts[s]) if s != 0 else ""
        return (
            f'<div class="{cls}">'
            f'<div class="seat-name">{html.escape(seat_names[s])}</div>'
            f'{backs}'
            f'<div class="seat-meta">{html.escape(seat_metas[s])}</div>'
            f'</div>'
        )

    c_n = render_card_html(trick_map.get(2))
    c_w = render_card_html(trick_map.get(1))
    c_e = render_card_html(trick_map.get(3))
    c_s = render_card_html(trick_map.get(0))
    badge = f'<div class="center-badge">{html.escape(center_label)}</div>' if center_label else ""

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
        '</div>'
    )
    st.markdown(table_html, unsafe_allow_html=True)


def render_hand_fan(cards: list[str], legal: set[str] | None = None, selected: set[str] | None = None) -> None:
    """Visual fan of the player's current hand directly above the action buttons."""
    sel_set = selected or set()
    items = []
    for c in cards:
        dim = (legal is not None) and (c not in legal)
        items.append(render_card_html(c, dimmed=dim, selected=(c in sel_set)))
    st.markdown(f'<div class="hand-strip">{"".join(items)}</div>', unsafe_allow_html=True)


def render_action_toolbar(prefix: str, can_discard: bool = True) -> tuple[bool, bool]:
    """Renders End / Discard and Save Snapshot buttons. Returns (discard_clicked, save_early_clicked)."""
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
    return end_clicked, save_clicked

def render_trick_history(
    rounds: list[dict],
    seat_names: list[str],
    title: str = "Hand Trick History",
    seat_count: int = 4,
) -> None:
    """Renders every completed trick of the current dealt hand as visual playing cards."""
    if not rounds:
        st.caption(f"{title}: no completed tricks yet this hand.")
        return

    with st.expander(f"{title} ({len(rounds)} round{'s' if len(rounds) != 1 else ''})", expanded=True):
        for rnd in reversed(rounds):
            t_no = rnd.get("trick_no", "?")
            winner = rnd.get("winner", 0)
            extra = rnd.get("extra", "")
            cards_map = rnd.get("cards", {})
            win_lbl = seat_names[winner] if 0 <= winner < len(seat_names) else "—"

            slots = []
            for s in range(seat_count):
                c = cards_map.get(s)
                s_lbl = seat_names[s].split()[0]
                badge = "👑 " if s == winner else ""
                slots.append(
                    f'<div style="display:inline-flex;flex-direction:column;align-items:center;gap:3px;">'
                    f'<span style="font-size:0.72rem;color:#F3E5AB;">{badge}{html.escape(s_lbl)}</span>'
                    f'{render_card_html(c)}'
                    f'</div>'
                )
            meta = f" • {html.escape(extra)}" if extra else ""
            st.markdown(
                f'<div class="card-slate" style="padding:10px 12px;margin-bottom:8px;">'
                f'<div class="card-label">Trick {t_no} • Won by {html.escape(win_lbl)}{meta}</div>'
                f'<div style="display:flex;gap:12px;flex-wrap:wrap;align-items:flex-end;margin-top:4px;">'
                f'{"".join(slots)}</div></div>',
                unsafe_allow_html=True,
            )

def render_practice_hands(hands: list[list[str]], seat_names: list[str], prefix: str) -> None:
    """Optional toggle to inspect AI hands face-up during a hand."""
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
