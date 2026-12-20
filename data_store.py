import uuid
from datetime import datetime
from zoneinfo import ZoneInfo
import pandas as pd
import streamlit as st
from streamlit_gsheets import GSheetsConnection

SCHEMAS = {
    "Game_History": [
        "ID",
        "Date",
        "Game",
        "Difficulty",
        "Result",
        "Score_Or_Moves",
        "Key_Blunder",
        "Lesson",
        "PGN_Or_Meta",
    ],
    "Logins": ["Timestamp", "Player", "App_Name", "Event"],
}


def now_local_str() -> str:
    try:
        dt = datetime.now(ZoneInfo("America/New_York"))
    except Exception:
        dt = datetime.now()
    return dt.strftime("%Y-%m-%d %I:%M %p")


def today_iso() -> str:
    try:
        return datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    except Exception:
        return datetime.now().strftime("%Y-%m-%d")


def make_id(prefix: str = "GM") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


def get_conn():
    return st.connection("gsheets", type=GSheetsConnection)


@st.cache_data(ttl=60, show_spinner=False)
def load_sheet_cached(tab_name: str) -> pd.DataFrame:
    cols = SCHEMAS.get(tab_name, [])
    try:
        conn = get_conn()
        df = conn.read(worksheet=tab_name, ttl=0)
        if df is None or df.empty:
            return pd.DataFrame(columns=cols)
        df = df.dropna(how="all")
        for c in cols:
            if c not in df.columns:
                df[c] = ""
        return df[cols].copy()
    except Exception:
        return pd.DataFrame(columns=cols)


def clear_sheet_cache() -> None:
    load_sheet_cached.clear()


def append_row(tab_name: str, row_dict: dict) -> bool:
    try:
        conn = get_conn()
        df = load_sheet_cached(tab_name)
        cols = SCHEMAS[tab_name]
        clean = {c: row_dict.get(c, "") for c in cols}
        new_df = pd.concat([df, pd.DataFrame([clean])], ignore_index=True).fillna("")
        conn.update(worksheet=tab_name, data=new_df)
        clear_sheet_cache()
        return True
    except Exception as exc:
        st.error(f"Could not save to `{tab_name}`: {exc}")
        return False


def update_row_by_id(tab_name: str, record_id: str, updates: dict) -> bool:
    try:
        conn = get_conn()
        df = load_sheet_cached(tab_name)
        if df.empty or "ID" not in df.columns:
            return False
        mask = df["ID"].astype(str) == str(record_id)
        if not mask.any():
            return False
        idx = df[mask].index[0]
        for k, v in updates.items():
            if k in df.columns:
                df.loc[idx, k] = v
        conn.update(worksheet=tab_name, data=df.fillna(""))
        clear_sheet_cache()
        return True
    except Exception as exc:
        st.error(f"Could not update `{tab_name}`: {exc}")
        return False


def delete_row_by_id(tab_name: str, record_id: str) -> bool:
    try:
        conn = get_conn()
        df = load_sheet_cached(tab_name)
        if df.empty or "ID" not in df.columns:
            return False
        mask = df["ID"].astype(str) == str(record_id)
        if not mask.any():
            return False
        cleaned = df[~mask].reset_index(drop=True).fillna("")
        conn.update(worksheet=tab_name, data=cleaned)
        clear_sheet_cache()
        return True
    except Exception as exc:
        st.error(f"Could not delete from `{tab_name}`: {exc}")
        return False


def record_login(player: str, app_name: str = "Strategy Games Arcade") -> None:
    try:
        conn = get_conn()
        df = load_sheet_cached("Logins")
        row = pd.DataFrame([{
            "Timestamp": now_local_str(),
            "Player": player,
            "App_Name": app_name,
            "Event": "PIN Unlock",
        }])
        conn.update(worksheet="Logins", data=pd.concat([df, row], ignore_index=True).fillna(""))
        clear_sheet_cache()
    except Exception:
        pass
