# AI 線上客服系統

用聊天介面查詢 ComfyUI 知識庫。Streamlit 會用 `paraphrase-multilingual-mpnet-base-v2` 的 CPU 量化版把問題轉成 768 維向量，再呼叫 Supabase 的 `public.match_comfyui_qa`，顯示 `public.comfyui_qa` 中最相近的答案與原始問題。每次送出的問題會個別查詢，對話紀錄保留在瀏覽器工作階段。此模型僅供教學展示。[模型說明](https://huggingface.co/sentence-transformers/paraphrase-multilingual-mpnet-base-v2)

## 1. 準備 Supabase

1. 在 Supabase Dashboard 的 **SQL Editor** 執行 [comfyui_qa_supabase.sql](comfyui_qa_supabase.sql)，建立資料表與查詢函式。如果已建立，可直接確認資料表有問答資料。
2. 若資料表為空，在 **Table Editor → `comfyui_qa` → Import data from CSV** 匯入 [comfyui_qa_merged_768.csv](comfyui_qa_merged_768.csv)。CSV 包含 `id`、`question`、`answer`、`embedding`。若已匯入，請跳過這一步以避免重複的主鍵。可用 SQL 檔末段註解的範例確認筆數、向量維度和 RPC 回傳值。
3. 取得 Supabase 專案 URL 與伺服器端金鑰。使用 `sb_secret_...` 或舊版 `service_role` 金鑰，並將金鑰放在本機 `.env` 或 Streamlit Secrets。[Supabase API Key 說明](https://supabase.com/docs/guides/getting-started/api-keys)

## 2. 本機啟動

安裝 [Python 3.13](https://www.python.org/downloads/) 和 [uv](https://docs.astral.sh/uv/getting-started/installation/)，在專案根目錄的 `.env` 填入自己的設定。

```dotenv
SUPABASE_URL=https://YOUR_PROJECT_REF.supabase.co
SUPABASE_KEY=YOUR_SUPABASE_SECRET_OR_SERVICE_ROLE_KEY
```

Windows 可雙擊 `start_streamlit.bat`，或從專案根目錄執行下列指令。用瀏覽器開啟 `http://127.0.0.1:8501`，按 `Ctrl+C` 停止服務。

```powershell
uv run --no-project --with-requirements support_app/requirements.txt streamlit run support_app/app.py
```

第一次送出查詢時，伺服器會從 Hugging Face 下載約 280 MB 的 ONNX 模型及 tokenizer，請等候下載完成。之後會重用磁碟快取與已載入的模型。

## 3. 上傳 GitHub 並部署至 Streamlit Community Cloud

1. 將專案提交並推送到 GitHub。若這個資料夾尚未建立 Git 儲存庫，先在 GitHub 建立空的儲存庫，再從專案根目錄執行下列指令。先檢查 `git status --short`，確認 `.env`、`.streamlit/secrets.toml`、`.cache/` 和 `.venv/` 未列入提交。

   ```powershell
   git init -b main
   git add .
   git status --short
   git commit -m "Build ComfyUI Streamlit support chat"
   git remote add origin https://github.com/YOUR_ACCOUNT/YOUR_REPO.git
   git push -u origin main
   ```

2. 到 [Streamlit Community Cloud](https://share.streamlit.io/) 建立 App，選擇 GitHub 儲存庫與分支，將 **Main file path** 填為 `support_app/app.py`。Cloud 會使用入口同目錄的 `support_app/requirements.txt` 安裝依賴。[Community Cloud 相依套件說明](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies)
3. 在 **Advanced settings** 選擇 **Python 3.13**，於 **Secrets** 貼上以下 TOML 並換成實際值。設定優先順序為 Streamlit Secrets、環境變數、`.env`。[Community Cloud 部署說明](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)

   ```toml
   SUPABASE_URL = "https://YOUR_PROJECT_REF.supabase.co"
   SUPABASE_KEY = "YOUR_SUPABASE_SECRET_OR_SERVICE_ROLE_KEY"
   ```

4. 點 **Deploy**。開啟部署網址，輸入「KSampler 的步數有什麼作用？」確認顯示答案與相符問答。

### 排查查詢失敗

- Supabase 回傳 `401` 或 `403` 時，確認 URL 與金鑰屬於同一專案。查詢函式的執行權授予 `service_role`。
- Supabase 回傳 `404` 或 `PGRST202` 時，確認該專案已執行 [comfyui_qa_supabase.sql](comfyui_qa_supabase.sql)，且 Data API 已公開 `public` schema。函式已存在時，可執行 `notify pgrst, 'reload schema';` 重載 API 結構快取。[PostgREST PGRST202 排查說明](https://supabase.com/kb/troubleshooting/postgrest-error-pgrst202-could-not-find-the-function-in-the-schema-cache-a668cf)
- 畫面顯示沒有可用的問答時，確認 `comfyui_qa` 已匯入含 `embedding` 的 CSV。

## 修改頁面樣式

Tailwind 原始樣式在 `support_app/tailwind.input.css`，Streamlit 會直接載入已編譯的 `support_app/tailwind.css`。修改樣式後，使用獨立版 Tailwind CLI v4.1.18 從專案根目錄重新編譯，並提交兩份檔案。正式部署只需 Python 依賴。[Tailwind CLI v4.1.18 下載](https://github.com/tailwindlabs/tailwindcss/releases/tag/v4.1.18)

```powershell
tailwindcss -i ./support_app/tailwind.input.css -o ./support_app/tailwind.css
```

## 資料表結構檢視工具

在 Supabase 的 SQL Editor 執行 [supabase_schema_rpc.sql](schema_viewer/supabase_schema_rpc.sql)，即可另外啟動原有的欄位、約束與索引檢視工具，使用相同的 Supabase 設定。

```powershell
uv run --no-project --with-requirements schema_viewer/requirements.txt streamlit run schema_viewer/app.py
```

若檢視工具回報 `PGRST202`，請在 `SUPABASE_URL` 對應的專案執行 `select to_regprocedure('public.get_comfyui_qa_schema()');` 確認函式已安裝，再重載 API 結構快取。
