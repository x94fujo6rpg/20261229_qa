import json
import logging
import os
from pathlib import Path

import httpx
import numpy as np
import streamlit as st
from dotenv import load_dotenv


MODEL_ID = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"
MODEL_REVISION = "00a11c738523d461ea7d90f1159bbbe3884d4d33"
MODEL_FILE = "onnx/model_quint8_avx2.onnx"
EMBEDDING_SIZE = 768
MAX_TOKENS = 128
ROOT_DIR = Path(__file__).resolve().parents[1]
LOGGER = logging.getLogger(__name__)


class SearchError(Exception):
    """可安全顯示在聊天介面的錯誤訊息。"""


def supabase_settings():
    # Cloud Secrets 優先，接著是環境變數與本機專案根目錄的 .env。
    load_dotenv(ROOT_DIR / ".env")
    try:
        secrets = st.secrets.to_dict()
    except FileNotFoundError:
        secrets = {}
    url = str(secrets.get("SUPABASE_URL") or os.getenv("SUPABASE_URL", "")).strip()
    key = str(secrets.get("SUPABASE_KEY") or os.getenv("SUPABASE_KEY", "")).strip()
    return url, key


@st.cache_resource(show_spinner=False)
def load_encoder():
    # 第一次查詢才下載公開模型。CPU 量化版可與原模型向量比較，並降低部署的記憶體用量。
    import onnxruntime as ort
    from huggingface_hub import hf_hub_download
    from tokenizers import Tokenizer

    get_file = {"repo_id": MODEL_ID, "revision": MODEL_REVISION, "token": False}
    tokenizer = Tokenizer.from_file(hf_hub_download(filename="tokenizer.json", **get_file))
    tokenizer.enable_truncation(max_length=MAX_TOKENS)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    session = ort.InferenceSession(
        hf_hub_download(filename=MODEL_FILE, **get_file),
        sess_options=options,
        providers=["CPUExecutionProvider"],
    )
    return tokenizer, session


def embed_question(question):
    try:
        tokenizer, session = load_encoder()
        tokens = tokenizer.encode(question)
        inputs = {
            "input_ids": np.asarray([tokens.ids], dtype=np.int64),
            "attention_mask": np.asarray([tokens.attention_mask], dtype=np.int64),
        }
        hidden_states = session.run(["last_hidden_state"], inputs)[0]

        # 沿用原始 Sentence Transformer 的 attention-mask mean pooling。
        mask = inputs["attention_mask"][..., None]
        vector = ((hidden_states * mask).sum(axis=1) / mask.sum(axis=1))[0]
        if vector.shape != (EMBEDDING_SIZE,) or not np.isfinite(vector).all():
            raise ValueError("Unexpected embedding shape or values")
        return vector.tolist()
    except Exception as error:
        LOGGER.warning("Embedding failed (%s)", type(error).__name__)
        raise SearchError("目前無法將問題轉成查詢向量，請稍後再試。") from error


def search_answer(question, url, key):
    vector = embed_question(question)
    headers = {"apikey": key, "Content-Profile": "public"}
    if key.startswith("eyJ"):
        # 舊版 service_role JWT 也需要放在 Authorization 標頭。
        headers["Authorization"] = f"Bearer {key}"

    try:
        # pgvector 接受以字串表示的 [值, ...]，RPC 依餘弦相似度取最接近的一筆。
        response = httpx.post(
            f"{url.rstrip('/')}/rest/v1/rpc/match_comfyui_qa",
            headers=headers,
            json={"query_embedding": json.dumps(vector, allow_nan=False), "match_count": 1},
            timeout=12.0,
        )
        response.raise_for_status()
        rows = response.json()
        if not isinstance(rows, list):
            raise ValueError("Expected a list of FAQ matches")
        if not rows:
            return None
        row = rows[0]
        if not isinstance(row, dict) or any(
            not isinstance(row.get(field), str) or not row[field].strip()
            for field in ("question", "answer")
        ):
            raise ValueError("FAQ match has no question or answer")
        return row
    except httpx.HTTPStatusError as error:
        status = error.response.status_code
        LOGGER.warning("Supabase FAQ RPC returned HTTP %s", status)
        if status in (401, 403, 404):
            raise SearchError("知識庫目前無法存取，請聯絡管理者檢查 Supabase 設定。") from error
        raise SearchError("知識庫暫時無法完成查詢，請稍後再試。") from error
    except (httpx.RequestError, httpx.InvalidURL, ValueError) as error:
        LOGGER.warning("Supabase FAQ RPC failed (%s)", type(error).__name__)
        raise SearchError("知識庫暫時無法完成查詢，請稍後再試。") from error
