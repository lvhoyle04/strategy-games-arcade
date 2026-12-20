import streamlit as st

st.set_page_config(
    page_title="Strategy Games Arcade",
    page_icon="♟️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

from ui_kit import inject_theme
from data_store import record_login
from game_pages.lobby import render_lobby
from game_pages.chess_game import render_chess_game
from game_pages.connect4_game import render_connect4_game
from game_pages.reversi_game import render_reversi_game
from game_pages.hearts_game import render_hearts_game
from game_pages.spades_game import render_spades_game
from game_pages.euchre_game import render_euchre_game

inject_theme()

if "arc_user" not in st.session_state:
    st.session_state.arc_user = None

# ==========================================
# PIN AUTHENTICATION GATE
# ==========================================
if not st.session_state.arc_user:
    st.markdown('<div class="hub-title">♟️ STRATEGY GAMES ARCADE</div>', unsafe_allow_html=True)
    st.markdown('<div class="hub-sub">Chess • Connect 4 • Reversi • Hearts • Spades • Euchre</div>', unsafe_allow_html=True)

    c1, c2, c3 = st.columns([1, 1.2, 1])
    with c2:
        players_cfg = st.secrets.get("players", {"Lukas": {"pin": "0000", "is_admin": True}})
        player_names = list(players_cfg.keys())
        sel_player = st.selectbox("Profile", player_names)
        pin_input = st.text_input("4-Digit PIN", type="password", max_chars=4)
        if st.button("Enter Arcade", type="primary", use_container_width=True):
            rec = players_cfg.get(sel_player, {})
            if str(pin_input) == str(rec.get("pin", "")):
                st.session_state.arc_user = sel_player
                record_login(sel_player, "Strategy Games Arcade")
                st.rerun()
            else:
                st.error("Invalid PIN.")
    st.stop()

# ==========================================
# AUTHENTICATED SHELL
# ==========================================
apps_cfg = st.secrets.get("apps", {})
hub_url = str(apps_cfg.get("hub_url", "")).strip()
poker_url = str(apps_cfg.get("poker_url", "")).strip()

top_l, top_mid, top_r = st.columns([3.8, 1.4, 0.9])
with top_l:
    st.markdown('<div class="hub-title">♟️ STRATEGY GAMES ARCADE</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="hub-sub">Signed in as <b>{st.session_state.arc_user}</b> • Synced to Daily Hub</div>', unsafe_allow_html=True)
with top_mid:
    st.write("")
    if hub_url:
        st.link_button("Back to Daily Hub", hub_url, use_container_width=True)
    elif poker_url:
        st.link_button("Open Poker App", poker_url, use_container_width=True)
with top_r:
    st.write("")
    if st.button("Log Out", use_container_width=True):
        st.session_state.arc_user = None
        st.rerun()

pages = [
    st.Page(render_lobby, title="Lobby & Stats", icon="🏆", url_path="lobby", default=True),
    st.Page(render_chess_game, title="Chess", icon="♟️", url_path="chess"),
    st.Page(render_connect4_game, title="Connect 4", icon="🟡", url_path="connect-4"),
    st.Page(render_reversi_game, title="Reversi", icon="⚫", url_path="reversi"),
    st.Page(render_hearts_game, title="Hearts", icon="♥️", url_path="hearts"),
    st.Page(render_spades_game, title="Spades", icon="♠️", url_path="spades"),
    st.Page(render_euchre_game, title="Euchre", icon="🃏", url_path="euchre"),
]

pg = st.navigation(pages, position="top")
pg.run()
