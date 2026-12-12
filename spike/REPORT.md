# Spike REPORT: General AgentBench（arXiv 2602.18998）の Table 2 を Tau2-Bench × GPT-OSS-120B で再現できるか

- 日付: 2026-12-11（締切 12/13 23:59 AoE）
- リポジトリ: `cxcscmu/General-AgentBench` @ `35f5c027c31ddcb3366b28674c6cb2957460c0e2`（サブモジュールなし。benchmarks はリポジトリ内に同梱）
- tau2 データ: `sierra-research/tau2-bench` @ `c5b2d228d850c59b749b93cf32c4745d3aa53967`（v0.2.1-dev）
- **このスパイクの支出: $0.1195**（3 エピソード + 疎通確認。上限 $5）
- 凡例: **[確認済]** = コード・ログ・実行で確かめた / **[推定]** = 推論で、未検証

---

## (a) 判定: **GO**（ただし「General」の定義を論文に合わせて修正すること）

- パイプラインは端から端まで動いた [確認済]。HF Inference Providers 経由の GPT-OSS-120B（agent・user simulator とも）で、tau2 公式 evaluator が報酬を出すところまで確認。
- 費用は無視できる水準 [確認済]。1 エピソード $0.008〜$0.09。50×2×3 でも、論文と同じ設定（下記 G100）なら推定 $5〜10（後述）。
- **想定外の朗報** [確認済]: リポジトリに論文の **GPT-OSS-120B × tau2 General 条件の公式トレース 50 件**（`general_agent/traces/baseline/tau2bench_OpenAI-oss-120B_distraction_100/`）が同梱されている。オフラインで再採点すると平均報酬は **26.0**（retail 25.0 / airline 40.0 / telecom 20.0）で、Table 2 の General 値 26.0 と完全に一致した。API を使わずに General 側の主張の一部を検証でき、Explainer 用の軌跡データとしても使える。
- 注意 [確認済]: 論文の GPT-OSS General は **「全 301 ツール」ではなく「必要ツール + ランダムな妨害ツール 100 個」**（`distraction_100`）。他モデルの tau2 トレースは `distraction_all`。計画の「301 ツールで比較」をそのまま実行すると、論文とは別条件の比較になる。

## (b) Baseline / General の切り替え方 [確認済: run.py / host.py / run_baseline.sh]

- フラグは `--distraction` ではなく **`run.py --distraction-count`**（`run_baseline.sh` では `--distraction`。既定値は `all`）。
- **どちらの条件でも、MCP サーバーは常に全部（35 個）起動する**（`get_all_servers()`）。条件によって変わるのは、エージェントに渡すツールスキーマだけ。
  - `--distraction-count 0` → タスクの必須サーバー（tau2 では `tau2-<domain>`）のツールだけ = **Baseline**（retail は 15 ツール。`__retail_apply_initial_state` などの内部ツール 4 個は除外）
  - `--distraction-count N` → 必須ツール + 他サーバーから**ツール単位で**ランダムに N 個（`seed = tool_seed(既定 0) + タスク index`）
  - `--distraction-count all` または省略 → フィルタなし。読み込んだ全ツール = General（all）
- 注意 [確認済]: 妨害ツールの候補には **他の tau2 ドメイン（airline/telecom）のツールも含まれる**。今回の G100 では、retail タスク中に `telecom_get_customer_by_phone` が呼ばれた（(g) 参照）。
- `run_from_task_file` はタスクごとに `max_steps=500 / max_tokens=32768 / temperature=0.7` を**強制上書き**する（CLI の値は無視される）。
- **[未確認・重要]** 論文の Baseline 63.0 が、このフレームワークの `distraction 0` で測られたのか、tau2-bench のネイティブ harness（専用のシステムプロンプト）で測られたのかは分からない。リポジトリに `distraction_0` のトレースはない。General エージェントのシステムプロンプトは汎用的な内容（Tool Selection 等）+ ドメインポリシー。本番前に論文 §実験設定を読んで確定させる必要がある。

### 追記（本実験前に確認）: 論文の Baseline 63.0 はどう測られたか

- **論文本文には書かれていない** [確認済]。arXiv HTML 版 v2 の全文を grep した。§3 の記述は "compare it against domain-specific evaluations"（§3 冒頭）だけで、harness も妨害ツール数も書かれていない。distraction・100 tools・ツール上限に当たる記述は全文に 0 件。
- **リポジトリ側の証拠からは、tau2 のネイティブ harness と判断** [推定、根拠は強い]:
  1. `benchmarks/tau2-bench/run.sh` と `sbatch_scripts/main/*/batch_run_*_{airline,retail,telecom}.sh` が `tau2 run --domain <d> --task-set-name <d>_lite --user-llm bedrock/openai.gpt-oss-120b-1:0 --user-llm-args '{"temperature": 0.0}' --agent-llm-args '{"temperature": 0.7}' --num-trials 1` を回している。sbatch の MODELS 表には `OpenAI-oss-120B` もある（コメントアウト状態）。
  2. 同梱の `traces/baseline/` には General 条件（`distraction_100` / `all`）のトレースしかなく、`distraction_0` は 1 件もない。
  3. README は B を "Run individual benchmarks independently: see benchmarks/instructions/" と案内している。
- `<d>_lite` のタスクファイル（`tasks_lite.json`）は .gitignore で除外されている。同梱の 50 タスク（`general_agent/data/tau2bench_benchmark.json`）からドメインごとに再構成した（`results/tau2_data_overlay/`）。所要は約 20 分で、1 時間以内に収まったので、**本実験の主 Baseline は tau2 ネイティブ harness（`B_native`）** にした。補助条件として、フレームワークの `--distraction-count 0`（`B_framework_d0`）も回し、harness の違いとツールプールの違いを切り分ける。
- 論文の Table 12 は、OpenAI-oss-120B の Tau2 General 1 run あたりの費用を $1.35 としている。本実験の G100 は 50 タスク換算で約 $3/run（自動ルーティング先の単価が違うため）[推定]。

### 追記: 公式 G100 トレースの「評価結果が空」19 件の正体 [確認済: `results/official_g100_rescore.json`]

- 19 件すべてに `error` フィールドがあり、tau2 evaluator（`Environment.set_state`）のリプレイ検査で例外になっていた。evaluator は記録されたツール呼び出しを新しい環境で再実行し、応答が記録と 1 文字でも違うと `ValueError` を出す。不一致の大半は、エージェントが **不正な引数**（存在しないパラメータ名、他ツールのスキーマを混ぜた引数など）で呼んだケース。フレームワークでは MCP 層の pydantic 検証エラー文が記録され、tau2 本体はリプレイ時に別の文言のエラーを返すので、必ず不一致になる。
- `spike/rescore_tau2.py` で、フレームワークと同じ変換を通して再採点した。
  - **strict**（tau2 そのまま）: 50/50 件が公式の報酬と一致し、平均 26.0。
  - **lenient**（リプレイの不一致を無視して状態だけ再生）: 19 件中 **1 件だけ**が 1.0 に変わり、平均 **28.0**。変わったのは airline 9 で、エージェントが `search_direct_flight` にフライト一覧を引数として渡していた。
- 結論: 19 件はほぼすべて**本当の失敗**（無効な呼び出しのあと DB が正解状態になっていない）。採点上のアーティファクトは 50 件中 1 件（+2.0pt）だけ。26.0 との比較は stored（strict）の値でそのまま行ってよい。ただし、例外で落ちることにより「部分的に正しい軌跡」が 0 点になる構造は、General 条件に固有のリスクとして注記する。

### User simulator [確認済]
- 既定値は `--user-model bedrock/openai.gpt-oss-120b-1:0`、`--user-temperature 0.0`（`run.py` と `run_baseline.sh` の両方）。つまり論文の user simulator も GPT-OSS-120B で、違いはプロバイダが Bedrock か HF かだけ。今回は `huggingface/openai/gpt-oss-120b` を使った（逸脱は軽微）。
- `--simulation-seed`（既定 300）から tau2 と同じ方法で seed を作り、user LLM に渡している。

## (c) 1 エピソードあたりの費用・時間と外挿

retail task `0`（order #W2378156 の交換。論文 G100 での報酬は 0）を 1 回ずつ実行した [確認済: `spike/summary.json`, `spike/cost_ledger.jsonl`]。

| 条件 | 公開ツール数 | 報酬 | tool calls | agent prompt/compl tokens | user-sim tokens | 費用 | エピソード時間 | プロセス全体 |
|---|---|---|---|---|---|---|---|---|
| Baseline (`0`) | 15 | **1.0** | 9 | 65,595 / 4,066 | 10,321 / 1,456 | **$0.0077** | 30 s | 53 s |
| General-100 (`100`, 論文と同じ設定) | 105 | **0.0** | 11 | 316,697 / 4,566 | 8,543 / 1,591 | **$0.0245** | 45 s | 67 s |
| General-all (`all`) | 245 | **1.0** | 10 | 579,242 / 4,263 | 13,165 / 1,659 | **$0.0873** | 71 s | 94 s |

- 費用はプロバイダが返す `usage.cost` をそのまま合計した [確認済]。自動ルーティング先は `x-inference-provider: openrouter`。実効単価は G-all だけ約 2 倍（$0.146/M）だった。ルーティング先の上流が呼び出しごとに変わる可能性がある [推定]。
- プロセス全体の時間には、35 サーバーの起動（約 23 秒）が 1 回含まれる。1 プロセスで複数タスクを流せば、この起動時間は分散される。
- 公式 G100 トレース 50 件の平均 [確認済]: agent prompt 167,703 tokens（中央値 142,592、最大 428,423）、出力 3,237 tokens、エピソード時間 平均 68 s / 最大 174 s、17.2 steps。

**外挿** [推定]。1 エピソードの単価は B ≈ $0.008、G100 ≈ $0.025、G-all ≈ $0.09 と置き、ばらつきを見て ×2 の安全係数を掛けた。

| 規模 | B | G100 | 合計（G=G100） | ×2 安全係数 | 参考: G=all の場合 | 逐次実行の所要時間（約 60 s/ep） | 3 run 並列 |
|---|---|---|---|---|---|---|---|
| 50 タスク × 2 条件 × 3 run（300 ep） | $1.2 | $3.8 | **≈ $5** | **≈ $10** | ≈ $15（×2 で $30） | 約 5 時間 | 約 1.7 時間 |
| 20 × 2 × 3（120 ep） | $0.5 | $1.5 | **≈ $2** | **≈ $4** | ≈ $6 | 約 2 時間 | 約 40 分 |

- telecom は長くなりやすい（公式トレースでは最大 174 s・428k tokens）。retail 1 件からの外挿なので、まず 5 タスク程度で単価を測り直すのがよい。
- HF Inference Providers のレート制限は未測定。並列実行は 3 プロセス程度から始めるのが無難。

## (d) 実際に公開されたツール数と論文の 301 の差 [確認済: `spike/list_tools.log`, run.log]

- 構成されたサーバー数は 35（tau2×3 + search + mathhay + terminalbench + swebench + mcp-bench 28）[確認済]。論文の「35 MCP servers」と一致。
- **起動できたのは 25/35 で、公開ツール数は 245（論文は 301、差は 56）**。
- 起動に失敗した 10 サーバー（ツール数は `run.py` のハードコード値）: Unit Converter (16), Math MCP (13), Google Maps (7), National Parks (6), Huge Icons (3), Metropolitan Museum (3), Context7 (2), Reddit (2), OKX Exchange (2), Time MCP (2) = **56**。245 + 56 = **301** となり、論文の値とぴったり合う [確認済]。
  - 原因: Node 製の 7 つは `npm install && build` が未実行（`dist/` や `build/` がない）。Python 製の Unit Converter と Time MCP はパッケージ未インストール（各ディレクトリでの `pip install -e` が必要）。Reddit はモジュールパスの問題 [推定]。いずれも外部キーではなくビルドの問題。Google Maps と National Parks は実行時に API キーが必要だが、**ツール一覧の取得にはキーは要らない** [推定]。
  - 公式トレースでは妨害ツールが呼ばれた形跡が 0 件 [確認済]。なので、失敗サーバーはスキーマだけ返すスタブで代用しても結果への影響は小さいと見込む [推定]。ただし G100 は「どの 100 個を引くか」が候補プールに依存するので、プールを 301 に揃える方が忠実。
- **キーや Docker について** [確認済]: Docker は今回の環境にない。それでも terminalbench / swebench の MCP サーバーは起動し、ツール一覧は取れた（実行時にだけ Docker が必要）。search は `SERPER_API_KEY` なしでも 4 ツールを公開した。tau2 の実験では、これらのツールは妨害として見せるだけなので、キーも Docker も不要。
- 秘密情報の扱い [確認済]: `mcpbench_server._build_env` は `os.environ` を丸ごと各サーバーに渡す（HF_TOKEN が第三者の MCP サーバー、特に「Hugging Face」サーバーに渡ってしまう）。`spike/guard_run.py` で、全サブプロセスの env から HF_TOKEN などを除去した。

## (e) ブロッカーと論文からの逸脱

**解消済みのブロッカー** [確認済]
1. `benchmarks/tau2-bench/data/` が `.gitignore` 対象で、クローンに DB・ポリシーがない → 上流 tau2-bench の `c5b2d22` から取得し、`TAU2_DATA_DIR` で指定。General-AgentBench 同梱の 50 タスクと null 以外のフィールドが全件一致し、retail ポリシーも公式トレースのシステムプロンプトと一致した。上流 HEAD（τ³ 1.0.0）はタスク定義が変わっているので**使えない**。
2. 論文の route `huggingface/openai/gpt-oss-120b:novita` は現在 `model_not_supported` → プロバイダ指定なし（自動ルーティング。実際は openrouter）に変更。
3. mcp 2.x では `mcp.server.fastmcp` が消えている → `mcp<2` に固定（1.30.0）。
4. `general_agent` の `pip install -e .` は hatchling のビルドに失敗 → インストールせず、`general_agent/` を cwd にして実行（run.py が自分で path を通す）。

**逸脱一覧**
| 項目 | 論文 / リポジトリ | スパイク |
|---|---|---|
| 環境 | conda env `one` | uv venv（Python 3.11）、`mcp==1.30.0`、`litellm==1.113.2`（`spike/pip-freeze.txt`） |
| agent の route | HF via Novita | HF 自動ルーティング（openrouter） |
| user simulator | Bedrock GPT-OSS-120B, T=0 | HF GPT-OSS-120B, T=0 |
| ツールプール | 301（35 サーバー） | 245（25 サーバー） |
| tau2 データ | 不明（gitignore） | 上流 `c5b2d22`（タスク一致を確認） |
| 妨害ツールの seed | タスク index（retail 0 は 50 件中の index 30） | 1 タスクのファイルなので index 0 |
| `uv run` を使うサーバー | — | Wikipedia / BioMCP / NASA が、初回起動時に vendor 内のサーバーディレクトリに `.venv` を作り、PyPI から依存を入れた |
| mcp-bench の `install.sh` | 前提になっている | **未実行**（sudo、`curl \| sh`、グローバル npm を含むため） |

**残っているリスク**
- Baseline の測り方が未確定（(b) 参照）。ここが最大の不確実性。
- 公式トレース 50 件のうち 19 件は `reward_info` が空のまま報酬 0（retail 11/20）。今回の G100 では、evaluator が別ドメインのツール呼び出しを再生しようとして `ValueError: Tool ... not found` で落ち、同じく空の reward_info になった。公式トレースの 19 件には別ドメインのツール呼び出しがないので、原因は別にある。要調査。General 条件での低下の一部が evaluator 側の例外によるものかもしれない [推定]。

## (f) 完全オフラインの `run.sh` は可能か

- **完全オフラインの再実行は不可能** [確認済]。agent も user simulator も LLM API 呼び出しが前提。
- **代替案は「保存済みログからの再採点」モード**で、実現可能 [確認済]。
  - `spike/analyze_official_traces.py` は、同梱の公式トレースから API なしで General 26.0 を再現した。
  - 本番では、自分の実行で得た `evaluations/*.json` と `traces/*.json` を保存しておけば、集計（平均・標準偏差・ドメイン別）と「最初に誤ったツール選択をした地点」の解析を、オフラインで何度でも再実行できる。
  - tau2 evaluator 自体（DB の再生）も、保存したメッセージ列があればオフラインで動く見込み [推定]。
- 公開リポジトリには「(1) API で実行する `run.sh`（HF_TOKEN が必要）」と「(2) `rescore.sh`（オフライン。同梱ログから表を再生成）」の 2 本を置くのが妥当。

## (g) G の軌跡が B から最初に分岐した地点 [確認済: `spike/summary.json`]

同じタスク・同じ seed でも T=0.7 のサンプリングがあるので、分岐が妨害ツールのせいとは限らない。1 サンプルの観察として記録する。

- **B**（報酬 1.0）: 最初の呼び出しは `retail_find_user_id_by_name_zip({"first_name":"Yusuf","last_name":"Rossi","zip":"19122"})`。ポリシーどおり本人確認から始めている。
- **G100**（報酬 0.0）: **最初の呼び出しでもう分岐**していて、`retail_get_order_details({"order_id":"W2378156"})` で本人確認より先に注文を見に行った。2 回目は **`telecom_get_customer_by_phone({"phone_number":"(215) 555-0198"})`**。別ドメイン（telecom）の妨害ツールを呼んでおり、電話番号も会話に一度も出ていない**作り話**。その後の `retail_exchange_delivered_order_items` は 3 回とも item_id エラーで失敗。さらに評価時に evaluator が telecom ツールの再生で例外を出し、`reward_info` が空のまま報酬 0 になった。
- **G-all**（報酬 1.0）: 最初は G100 と同じく `retail_get_order_details`。2 回目に `retail_find_user_id_by_email({"email":""})`（空の引数）を呼んだが立て直し、成功した。
- Explainer の候補: 「最初の誤ったツール選択」を、(i) 本人確認をとばした順序違反、(ii) 別ドメインのツール、(iii) 引数の作り話・空引数、に分類して見せる。公式 G100 トレース 50 件には、別サーバーのツール呼び出しが 0 件ある [確認済]。なので、論文条件での主な失敗は「妨害ツールを呼ぶこと」よりも、ツールが多いことによる手順や引数の劣化である可能性が高い [推定]。

---

## 成果物（`spike/`）
- `REPORT.md`（このファイル）、`COMMANDS.md`（実行したコマンド全部）
- `guard_run.py`（コスト上限 + サブプロセスからの秘密情報除去）、`run_spike.sh`、`list_tools.py`、`summarize_runs.py`、`analyze_official_traces.py`
- `runs/{baseline,general100,generalall}/`: `run.log`, `evaluations/`, `traces/`, `tool_calls.json`
- `summary.json`（条件ごとのスコア・tokens・費用・時間・最初の分岐点）、`cost_ledger.jsonl`（LLM 呼び出しごとの費用）
- `list_tools.log`（サーバーごとのツール一覧。listing スクリプトは最後に anyio の cancel-scope エラーで落ちたため `tool_pool.json` はない。全 35 サーバーの結果はログにある）
- `official_traces_gptoss_tau2_d100.json`（公式トレースの再採点結果）、`pip-freeze.txt`
- 秘密情報の確認: `spike/` と vendor の出力を実トークン文字列で grep し、該当 0 件 [確認済]

## 本番に向けた推奨（次の 1 日）
1. 論文本文で Baseline の測り方を確定させる（ネイティブ tau2 か `distraction 0` か）。
2. General は **`--distraction-count 100`** で行う（論文の GPT-OSS 条件）。可能なら失敗した 10 サーバーをビルドしてプールを 301 に揃える（npm build を読んでから実行。目安 30〜60 分）。無理ならプール 245 を逸脱として明記する。
3. まず 20×2×3（約 $4・並列で 1 時間以内）を回し、余裕があれば 50 タスクに広げる。3 run は `--simulation-seed` を変えて実行する。
4. Explainer は、公式 G100 トレース（API 不要）と自分の B/G トレースを比べ、「最初の誤ったツール選択」を 1 画面で見せる。

---
## 追記: 本実験の結果（2026-12-11）
本実験の結果は `results/SUMMARY.md` を参照。要点: 20 タスク × 3 run で B_native 60.0±10.0 → G100 23.3±7.6 となり、数値は再現した。ただし、同じフレームワークで妨害ツールを 0 にした条件も 23.3±2.9 で、G100 と同じだった。低下の主因は統合ツールプールではなく harness 側にあり、特に `tau2_server.py` が配列の要素型を `object` にしてパラメータ説明を捨てるスキーマのバグが大きい [確認済]。総支出は $6.09。

## 追記 2: スキーマ修正版（2026-12-11）
`tau2_server.py` のスキーマのバグを直して再実行した（seed 300, n=20）。フレームワーク内 d0 は 25→40 まで回復した。G100 は 15→20 にとどまり、B→G の低下は残った。判定は「verified、実装バグを付記」に改訂した（`results/SUMMARY.md` §0, §8）。総支出は $6.83。
