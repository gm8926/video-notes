# video-notes

把影片變成逐字稿和一份 Word 筆記，語音辨識全部在自己的 Mac 上跑。

[English](README.en.md)

- **貼網址：** YouTube、B 站等影片，優先抓影片自帶的字幕，沒有字幕才用本機 Whisper 轉錄。
- **邊播邊記（實驗功能）：** 選一個正在播影片的視窗，擷取那個 App 的聲音即時轉錄。
- **輸出 Word：** 重點、時間軸在前，完整逐字稿在後；時間可以點回影片的那一秒。逐字稿會自動轉成台灣用語的繁體中文。

## 需要什麼

- Apple 晶片的 Mac（Whisper 用 MLX 執行）
- [uv](https://docs.astral.sh/uv/)、`yt-dlp`、`ffmpeg`
- 只有「邊播邊記」需要：Xcode 命令列工具（`xcode-select --install`）

## 安裝

```bash
brew install uv yt-dlp ffmpeg
```

```bash
git clone https://github.com/gm8926/video-notes.git
```

```bash
cd video-notes
```

```bash
uv tool install .
```

第一次用 Whisper 時會自動下載語音模型 `mlx-community/whisper-large-v3-turbo`，之後可離線辨識。

## 使用

### 影片網址

```bash
video-notes url "https://www.youtube.com/watch?v=…" --lang zh
```

結果放在 `~/Documents/影片筆記/<時間>_<標題>/`，裡面有 `transcript.md`（逐字稿）和 `meta.json`（影片資料）。

| 選項 | 作用 |
|---|---|
| `--lang zh` | 指定語言；不寫就自動判斷 |
| `--whisper` | 不用字幕，一律重新辨識 |
| `--cookies chrome` | 讓 yt-dlp 讀取該瀏覽器的登入狀態；只在影片需要登入時使用 |

### 邊播邊記（實驗功能）

> 目前只用合成語音測過轉錄流程，還沒有實際擷取 App 聲音的完整測試，可能無法正常運作。歡迎回報結果。

```bash
video-notes windows
```

```bash
video-notes live --window 1234 --lang zh
```

停止時按 `Ctrl-C`，或執行 `video-notes stop <輸出資料夾>`。

- macOS 以 App 為單位擷取聲音，選瀏覽器視窗會錄到它所有分頁的聲音。
- 第一次使用要到「系統設定 → 隱私權與安全性 → 螢幕與系統錄音」，允許你用的終端機，再重新開啟它。
- 逐字稿的時間是「開始錄音後經過的時間」，不是影片本身的時間。

### 產生 Word 筆記

程式負責逐字稿和排版，**重點要由你或 AI 助手寫**。在輸出資料夾放一份 `notes.json`（格式見 [範例](examples/demo/notes.json)），再執行：

```bash
video-notes docx <輸出資料夾>
```

想先看成品，可以直接試範例：

```bash
video-notes docx examples/demo
```

文字裡的 `**詞**` 會變成紅色粗體，`==詞==` 會變成黃底粗體。`fixes` 可以修正逐字稿裡常見的辨識錯誤。

### 搭配 Claude Code

把 [`skill/video-notes`](skill/video-notes) 複製到 `~/.claude/skills/`，之後貼影片網址請 Claude 整理，它就會執行上面的步驟並撰寫 `notes.json`。

## 設定

| 環境變數 | 預設值 |
|---|---|
| `VIDEO_NOTES_DIR` | `~/Documents/影片筆記` |
| `VIDEO_NOTES_MODEL` | `mlx-community/whisper-large-v3-turbo` |

## 限制

- 語音辨識會出錯，人名、數字和專有名詞請對照原片。
- 為了去掉 Whisper 在靜音時的幻覺，含有「訂閱」「謝謝觀看」等字的短句會被略過。
- B 站網址只測過時間連結的格式，還沒有實際抓取測試。
- 目前只在 macOS 上使用過，Windows 和 Linux 不支援。

## 隱私與版權

聲音和逐字稿只留在你的電腦；連網只用來讀取影片與下載模型。使用 AI 助手寫重點時，逐字稿會交給你選的那個服務。

請只處理你有權使用的影片，並遵守影片網站的條款。錄下會議或通話前，先取得對方同意。

## 開發

```bash
uv run pytest
```

```bash
uv run ruff check .
```

歡迎回報問題。這個專案有使用 AI（Claude）協助撰寫。

## 授權

[MIT](LICENSE)
