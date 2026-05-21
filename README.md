# Windows AI Agent CaptainA

ローカル LLM で動作する Windows AI Agent。自然言語の指示でパソコンを操作することを目的としています。

## 機能

- **自然言語制御**：自然言語の会話でファイル操作、コマンド実行、ブラウザ制御、マウス・キーボード操作が可能
- **完全ローカル実行**：LLM とビジョンモデルはすべて手元の PC で推論。インターネット不要、データは外部に出ない
- **視覚理解**：スクリーンショットやローカル画像を読み込み、ビジョンモデルが座標付きのテキスト説明を返す
- **RAG メモリ**：BM25 で過去の会話サマリーを検索、意味的埋め込みでツール説明を検索し、コンテキストを動的に構築
- **破壊的操作の確認**：ファイル削除やウィンドウを閉じるなど危険な操作は、コードレベルでユーザー確認を強制

## 技術スタック

| コンポーネント | 採用技術 |
|---|---|
| LLM | Qwen2.5-14B-Instruct Q4_K_M（GGUF） |
| ビジョンモデル | Qwen2.5-VL-3B-Instruct Q4_K_M + mmproj Q8_0 |
| 推論エンジン | llama.cpp（Windows ネイティブバイナリ） |
| Python | 3.12、uv による仮想環境管理 |
| 推論フレームワーク | テキスト形式 ReAct（環境の制約により function calling 非使用） |
| ツール検索 | sentence-transformers + bge-small-zh |
| メモリ検索 | rank-bm25 |
| ブラウザ | Playwright（Chrome ヘッドフルモード） |
| スクリーンショット | mss + Pillow |

## ディレクトリ構成

```
.captaina/
├── captaina/          # メイン Python パッケージ
│   ├── agent.py       # ReAct メインループ
│   ├── chat.py        # 対話エントリーポイント
│   ├── llm.py         # LLM クライアントと設定
│   ├── vision.py      # ビジョンモデルクライアント
│   ├── server.py      # メイン LLM サービスのライフサイクル
│   ├── vision_server.py  # ビジョンサービスのライフサイクル（遅延起動）
│   ├── memory.py      # 短期対話履歴
│   ├── summarizer.py  # 終了時にサマリーを生成
│   └── tools/         # 利用可能なツール
│       ├── shell.py         # PowerShell コマンド実行
│       ├── file_ops.py      # ファイル読み書き・一覧・削除
│       ├── readimage.py     # スクリーンショット / 画像読み込み → ビジョンモデル
│       ├── browser.py       # Chrome ブラウザ制御
│       ├── keyboard_mouse.py  # マウス・キーボード操作
│       └── memo.py          # タスクプランの読み書き
├── rag/               # RAG システム
│   ├── retriever.py       # BM25 メモリ検索
│   └── tool_retriever.py  # 意味的ツール検索
├── config/
│   └── settings.yaml  # ランタイム設定
├── llama.cpp/         # 推論エンジンバイナリ（非管理対象）
├── models/            # モデルファイル（非管理対象）
├── memory/            # 対話履歴・参照ドキュメント（非管理対象）
├── .env               # 環境変数設定（非管理対象）
├── .env.example       # 設定テンプレート
├── pyproject.toml     # パッケージ定義
├── uv.lock            # 依存関係ロックファイル
└── setup.ps1          # 初回セットアップスクリプト
```

## クイックスタート

### 1. モデルファイルの準備

以下のファイルを `models/` ディレクトリに配置：

- メインモデル：`Qwen2.5-14B-Instruct-Q4_K_M.gguf`（約 9 GB）
- ビジョンモデル：`Qwen2.5-VL-3B-Instruct-Q4_K_M.gguf`（約 1.8 GB）
- ビジョン投影：`mmproj-Qwen2.5-VL-3B-Instruct-Q8_0.gguf`（約 806 MB）

llama.cpp の Windows バイナリ（CUDA DLL 含む）を `llama.cpp/` ディレクトリに配置。

### 2. 環境変数の設定

```powershell
cp .env.example .env
```

`.env` を編集し、実際のモデルファイル名を入力。

### 3. 依存関係のインストール

```powershell
.\setup.ps1
```

### 4. 起動

```powershell
captaina          # ターミナルで入力、対話モードに入る
```

## コマンド一覧

| コマンド | 機能 |
|---|---|
| `/exit` | 終了（サマリー生成 → キャッシュクリア → サービス停止） |
| `/new` | 現在のセッションをアーカイブして新しい会話を開始 |
| `/clear` | 履歴を消去（終了しない） |
| `/stop` | 実行中のタスクを中断 |
| `/help` | ヘルプを表示 |

## 利用可能なツール

| ツール | 機能 |
|---|---|
| `shell` | PowerShell コマンドを実行 |
| `file_ops` | ファイルの読み書き・ディレクトリ一覧・削除 |
| `readimage` | スクリーンショットやローカル画像を読み込み、ビジョンモデルが座標付きで説明 |
| `browser` | Chrome ブラウザのナビゲーション・コンテンツ読み取り・要素座標取得 |
| `keyboard_mouse` | マウスクリック/移動/スクロール、キーボード入力/ショートカット |
| `memo` | タスクプランの読み書き（`memory/short/plan.md`） |

ツールは随時追加中

## 設定

`config/settings.yaml`：

```yaml
agent:
  verbose: false      # true にすると LLM の生出力とツール呼び出し詳細を表示
  max_iterations: 20  # 1 タスクあたりの最大 ReAct イテレーション数
```

`.env`（`.env.example` を参照）：

```
# メイン LLM モデル（llama.cpp、ポート 8080）
LLM_BASE_URL=http://localhost:8080/v1
LLM_MODEL=your-model-name
LLM_TEMPERATURE=0.7
LLM_CTX_SIZE=16384

# ビジョンモデル（llama.cpp、ポート 8081）
VISION_BASE_URL=http://localhost:8081/v1
VISION_API_KEY=
VISION_MODEL=your-vision-model-name
VISION_PORT=8081
VISION_MODEL_PATH=models\your-vision-model.gguf
VISION_MMPROJ_PATH=models\your-mmproj.gguf
```

## デモ

AI Agent の動作を簡単にデモしました。まず Agent に自己紹介をさせ、次に PC 上で指定ファイルを検索して削除しました。最後にインターネットで ACM の公式サイトを検索しました。

![sample](images/sample.png)

## 注意事項

- 実用的な推論速度を得るには NVIDIA GPU（CUDA 13.1+）が必要
- `memory/history/` 内の古いサマリーは BM25 で検索されコンテキストに注入されます。情報が古い場合は該当ファイルを手動で削除してください
- ツールを追加した場合は `memory/reference/skills/<tool_name>.txt` も必ず更新してください。更新しないと Agent がツールを検索できません

## 考察

現時点ではローカル実行モデルを使用しており、LLM モデルは約 14B、VLM モデルは約 3B のサイズのため、推論能力と画像解釈能力に上限があります。  
ローカル GPU を使用しているため、VRAM の制限により LLM モデルへ入力できるコンテキスト長も制限されます。  
Agent の能力向上のためには、API 経由でより高性能な推論モデルを利用することが考えられます。
