import os
from pathlib import Path

import httpx
import streamlit as st
from dotenv import load_dotenv


RPC_NAME = "get_comfyui_qa_schema"
SECTIONS = {"columns": "欄位", "constraints": "約束", "indexes": "索引"}
COLUMN_ORDER = {
    "columns": ("欄位", "資料型別", "允許 NULL", "預設值", "註解"),
    "constraints": ("名稱", "定義"),
    "indexes": ("名稱", "定義"),
}


def load_schema(url, key):
    headers = {"apikey": key, "Content-Profile": "public"}
    if key.startswith("eyJ"):
        headers["Authorization"] = f"Bearer {key}"

    response = httpx.post(
        f"{url.rstrip('/')}/rest/v1/rpc/{RPC_NAME}",
        headers=headers,
        json={},
        timeout=10,
    )
    response.raise_for_status()
    schema = response.json()
    if schema is not None and (
        not isinstance(schema, dict)
        or any(not isinstance(schema.get(section), list) for section in SECTIONS)
    ):
        raise ValueError("Unexpected schema response")
    return schema


def main():
    st.set_page_config(page_title="ComfyUI QA 資料表結構", layout="wide")
    st.title("ComfyUI QA 資料表結構")
    st.caption("Supabase · public.comfyui_qa")

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    try:
        secrets = st.secrets.to_dict()
    except FileNotFoundError:
        secrets = {}
    url = secrets.get("SUPABASE_URL") or os.getenv("SUPABASE_URL")
    key = secrets.get("SUPABASE_KEY") or os.getenv("SUPABASE_KEY")
    if not url or not key:
        st.info("請在專案根目錄的 .env、Streamlit Secrets 或環境變數設定 SUPABASE_URL 和 SUPABASE_KEY。")
        return

    st.button("重新讀取結構")
    try:
        with st.spinner("正在讀取 Supabase 資料表結構…"):
            schema = load_schema(url, key)
    except httpx.HTTPStatusError as error:
        status = error.response.status_code
        if status in (401, 403):
            st.error("Supabase 拒絕存取。請確認 API Key 屬於此專案，且為 secret 或 service_role key。")
        elif status == 404:
            try:
                payload = error.response.json()
            except ValueError:
                payload = None
            if isinstance(payload, dict) and payload.get("code") == "PGRST202":
                st.error("PostgREST 的結構快取找不到 public.get_comfyui_qa_schema()（PGRST202）。請依 README 檢查函式是否存在於 SUPABASE_URL 對應的專案，再重載快取。")
            else:
                st.error("Supabase API 路由回傳 HTTP 404。請確認 SUPABASE_URL 是專案的 API URL。")
        else:
            st.error(f"Supabase 無法讀取資料表結構（HTTP {status}）。")
        return
    except (httpx.RequestError, httpx.InvalidURL, ValueError):
        st.error("無法讀取 Supabase 資料表結構。請確認 SUPABASE_URL 和網路連線。")
        return

    if schema is None:
        st.warning("目前連線的資料庫找不到 public.comfyui_qa。")
        return

    for section, label in SECTIONS.items():
        st.subheader(label)
        rows = schema[section]
        if rows:
            st.dataframe(
                rows, column_order=COLUMN_ORDER[section], hide_index=True, width="stretch"
            )
        else:
            st.caption(f"沒有{label}。")


if __name__ == "__main__":
    main()
