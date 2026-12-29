from html import escape
import logging
from pathlib import Path

import streamlit as st

from qa_search import SearchError, load_encoder, search_answer, supabase_settings


STYLE_PATH = Path(__file__).with_name("tailwind.css")
LOGGER = logging.getLogger(__name__)
WELCOME = {
    "role": "assistant",
    "text": "你好！我可以從 ComfyUI 知識庫查找安裝、節點與工作流程的常見解答。",
    "example": "試著問「KSampler 的步數有什麼作用？」",
}


def render_message(role, text, source="", example=""):
    is_user = role == "user"
    avatar = "你" if is_user else "✦"
    label = "你" if is_user else "AI 客服"
    detail = ""
    if source:
        detail = f'<p class="qa-source"><strong>相符問答</strong> {escape(source)}</p>'
    elif example:
        detail = f'<p class="qa-example">{escape(example)}</p>'

    # 使用者輸入與資料庫回傳的文字一律跳脫，讓自訂 HTML 只負責氣泡排版。
    st.html(f"""
        <article class="qa-message qa-message--{role}">
            <span class="qa-avatar" aria-hidden="true">{avatar}</span>
            <div class="qa-bubble">
                <div class="qa-speaker">{label}</div>
                <p class="qa-message-text">{escape(text)}</p>
                {detail}
            </div>
        </article>
    """)


def get_reply(question):
    url, key = supabase_settings()
    if not url or not key:
        return {"text": "知識庫尚未連線，請聯絡管理者設定 Supabase。"}

    try:
        match = search_answer(question, url, key)
    except SearchError as error:
        return {"text": str(error)}

    if match is None:
        return {"text": "目前知識庫沒有可用的問答，請稍後再試。"}
    return {"text": match["answer"], "source": match["question"]}


def main():
    st.set_page_config(page_title="AI 線上客服系統", page_icon="💬", layout="wide")

    try:
        with st.spinner("正在準備搜尋模型…首次使用可能需要下載模型。"):
            load_encoder()
    except Exception:
        LOGGER.exception("Failed to prepare the search model")
        st.error("搜尋模型準備失敗，請重試。")
        st.button("重試", type="primary")
        return

    styles = STYLE_PATH.read_text(encoding="utf-8")
    # 只在這裡載入專案內編譯好的 CSS，聊天文字由 render_message 跳脫後顯示。
    st.markdown(f"<style>\n{styles}\n</style>", unsafe_allow_html=True)

    # Session State 讓表單提交後保留這個瀏覽器工作階段的對話。
    if "qa_messages" not in st.session_state:
        st.session_state.qa_messages = [WELCOME]
    messages = st.session_state.qa_messages

    with st.container(key="qa-shell"):
        st.html("""
            <section class="qa-hero" aria-labelledby="qa-title">
                <div class="qa-orbit" aria-hidden="true"><span></span></div>
                <div class="qa-hero-copy">
                    <p class="qa-brand"><span aria-hidden="true">✦</span> ComfyUI 知識庫</p>
                    <h1 id="qa-title">AI 線上客服系統</h1>
                    <p class="qa-intro">輸入你的 ComfyUI 問題，查找知識庫中最相近的解答。</p>
                </div>
            </section>
        """)

        with st.container(key="qa-panel"):
            st.html('<h2 class="qa-panel-title">客服對話</h2>')
            # 固定高度保留輸入區，並在新增訊息時捲動到最新回覆。
            conversation = st.container(height=250, border=False, key="qa-log", autoscroll=True)
            with conversation:
                for message in messages:
                    render_message(**message)

            with st.form("qa-composer", clear_on_submit=True, border=False):
                field, action = st.columns([4, 1], gap="small", vertical_alignment="bottom")
                with field:
                    question = st.text_input(
                        "你的 ComfyUI 問題",
                        placeholder="輸入你的問題…",
                        max_chars=500,
                        label_visibility="collapsed",
                    )
                with action:
                    submitted = st.form_submit_button(
                        "送出查詢", type="primary", icon=":material/send:", width="stretch"
                    )

            hint = st.empty()

        st.html("""
            <aside class="qa-notice" aria-label="使用提醒">
                <span class="qa-notice-icon" aria-hidden="true">i</span>
                <p><strong>使用提醒</strong><br>此模型僅供教學展示。回覆請以 ComfyUI 官方文件與實際操作為準。</p>
            </aside>
        """)

    if submitted and not question.strip():
        hint.warning("請先輸入問題再送出查詢。")
    elif submitted:
        user_message = {"role": "user", "text": question.strip()}
        with conversation:
            render_message(**user_message)
            with st.spinner("正在搜尋知識庫…"):
                reply = {"role": "assistant", **get_reply(user_message["text"])}
            messages.extend((user_message, reply))
            render_message(**reply)


if __name__ == "__main__":
    main()
