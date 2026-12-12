# 本実験 SUMMARY: General AgentBench Table 2（Tau2-Bench × GPT-OSS-120B）の検証

- 日付: 2026-12-11。対象の主張は、Tau2-Bench が **63.0±5.12（domain-specific, B）→ 26.0±1.32（General, G）** に下がるというもの。
- **総支出 $6.83**（スパイク $0.12、本実験 $5.97、スキーマ修正版 $0.74。上限 $9）。エピソードごとの費用は `episodes.jsonl` に記録した。
- 凡例: **[確認済]** = データ・コードで確かめた / **[推定]** = 推論で、未検証

## 0. 結論（推奨判定）※スキーマ修正版の追加実験（§8）を受けて改訂

**判定: verified（数値と低下の方向は再現した）。ただし、フレームワークに実装バグがあることを付記する。「低下はバグのせい」とする反証は、データからは支持されない。改訂前の「falsified 寄り」は撤回する。**

1. **数値は再現した** [確認済]。20 タスク × 3 run で、B_native は **60.0±10.0**、G100 は **23.3±7.6**。論文は 63.0→26.0。
2. **フレームワークに実装バグがある** [確認済]。`tau2_server.py` が、エージェントに見せるスキーマで配列の要素型を `object` にし、パラメータ説明を捨てている（§8、`falsification.md`）。
   - `item_ids` 系の呼び出しのうち型が不正だったもの:
     - バグ版のフレームワーク: **98%**（d0 699/713）、**97%**（G100 349/361）
     - ネイティブ: 0/18
     - 論文の公式 GPT-OSS トレース: **10/10**
   - 修正後は 0/12（d0 0/5、G100 0/7）。
3. **しかし、バグを直しても B→G の低下は残った**（§8。seed 300 の 1 run、n=20 なので不確実性は大きい）。

   | seed 300 の条件 | 成功率 |
   |---|---|
   | ネイティブ | 50 |
   | 修正版 d0 | **40** |
   | 修正版 G100 | **20** |
   | バグ版 d0 | 25 |
   | バグ版 G100 | 15 |

   - バグは「フレームワーク内の Baseline（d0）」を大きく下げていた: 25→40。retail は 37.5→75 で、ネイティブと同じ水準まで戻った。
   - 一方、論文の B はネイティブ harness なのでバグの影響を受けない。論文の G に対する影響も小さかった: G100 は 15→20（p=1.0）。
   - よって、**論文の Tau2 の差（63→26）を「バグによる見かけの差」として反証することはできない**。
4. 低下がどこから来るかの切り分け（seed 300・n=20 の 1 run）は **未確定（inconclusive）**。
   - ネイティブ→修正版 d0（harness とプロンプトの差）: −10pt（McNemar p=0.69）
   - 修正版 d0→修正版 G100（統合ツールプールの効果）: −20pt（5 対 1、p=0.22）
   - ネイティブ→修正版 G100: −30pt（6 対 0、**p=0.031**）
   - 方向は論文の主張（ツールプールが性能を下げる）と合う。ただし、有意性を示すには追加の run が必要。
5. 提出物としての位置づけ（提案）: **Best Verification の候補**（Tau2 の数値を独立に再現し、公式トレースの再採点でも 26.0 を確認）。これに、**実装バグの報告**（`falsification.md`。API 不要の再現スクリプト付き）を「再現性に関する付随の発見」として添える。主張そのものの反証としては出さない方がよい。

## 1. 条件と設定

| 条件 | harness | 見せるツール | 備考 |
|---|---|---|---|
| **B_native**（主 Baseline） | tau2-bench ネイティブ（`tau2 run --task-set-name <d>_lite`） | そのドメインの tau2 ツールのみ（ネイティブのスキーマ） | 同梱スクリプト `benchmarks/tau2-bench/run.sh` と sbatch の設定に合わせた [推定: 論文本文に記載なし、REPORT 参照] |
| **G100_framework**（論文の G） | General AgentBench `run.py` | 必須 + 妨害 100（`tool_seed` = 50 タスク中の index。論文の既定値と同じ） | 論文の公式トレースと同じ `distraction_100` |
| **B_framework_d0**（補助） | General AgentBench `run.py` | 必須のみ（`--distraction-count 0`） | harness の効果とツールプールの効果を切り分けるため |

- モデル: agent も user simulator も `huggingface/openai/gpt-oss-120b`（HF 自動ルーティング、実際は openrouter）。agent T=0.7、user T=0.0。
- seed: simulation seed の base は **300 / 301 / 302**（run 1/2/3）。ネイティブでは `--seed`、フレームワークでは `--simulation-seed` に同じ値を渡した。導出された user seed は `episodes.jsonl` の `simulation_seed` にある。
- タスク: **事前に固定した 20 タスク**（各ドメインで、同梱ファイルの先頭から retail 8 / airline 4 / telecom 8。`task_selection.json`）。
  - 50 タスクから減らした理由: パイロット（10 タスク・run 1）の実測で、50×3 は約 $10.6 と予測され、$9 を超えるため（`scale_decision.md`）。
  - パイロットの 10 エピソードは、そのまま seed 300 の結果の一部として使っている（設定は同一）。
- 分母: 各条件 **60/60 エピソード**（20 タスク × 3 run）がすべて揃っている。評価エラーは報酬 0 として分母に含めた。
  - 評価エラー: B_native 0、fw0 2（telecom の user ツールのリプレイ不一致）、G100 6（妨害ツール呼び出しのリプレイ例外）。
  - B_native に `agent_validation_error` での終了が 1 件ある（報酬 0 として集計）。

## 2. 結果（20 タスク × 3 run。± は run 平均 3 つの標準偏差。論文と同じ n=3 の定義）

| 条件 | 全体 | retail (8) | airline (4) | telecom (8) | run 平均 (300/301/302) |
|---|---|---|---|---|---|
| **B_native** | **60.0 ± 10.0** | 79.2 ± 7.2 | 66.7 ± 28.9 | 37.5 ± 12.5 | 50.0 / 60.0 / 70.0 |
| **G100_framework** | **23.3 ± 7.6** | 33.3 ± 7.2 | 41.7 ± 14.4 | 4.2 ± 7.2 | 15.0 / 30.0 / 25.0 |
| B_framework_d0（補助） | 23.3 ± 2.9 | 33.3 ± 7.2 | 41.7 ± 14.4 | 4.2 ± 7.2 | 25.0 / 25.0 / 20.0 |
| 論文 Table 2（50 タスク） | B 63.0 ± 5.12 → G 26.0 ± 1.32 | | | | |
| 論文の公式 G100 トレース（同じ 20 タスク、1 run） | 30.0 | | | | 50 タスク全体では 26.0（リプレイ不一致を許すと 28.0） |

- 差: B_native − G100 = **−36.7pt（相対 −61%）**。論文は −37.0pt（−58.7%）。
- 注意: 20 タスクはドメイン比（retail 40% / airline 20% / telecom 40%）が 50 タスクと同じだが、50 タスク全体の値とは直接比べられない。

### 費用と時間（1 エピソード平均）[確認済]

| 条件 | 費用 | 時間 | agent prompt tokens | tool calls |
|---|---|---|---|---|
| B_native | $0.0098 | 29 s | 81k | 10.2 |
| B_framework_d0 | $0.0390 | 98 s | 266k | 24.1 |
| G100_framework | $0.0507 | 105 s | 449k | 17.1 |

フレームワーク版は、妨害ツールがなくても tool calls が 2.4 倍になる。不正な引数で書き込み系ツールを何度も呼び直すためで、`results/raw/*/evaluations` で確認した。

## 3. タスク単位の対応比較（タスクごとの 3 run 平均報酬）

| 比較 | B が上 | G が上 | 同点 | 符号検定 p（両側） |
|---|---|---|---|---|
| B_native vs G100 | 13 | 1 | 6 | **0.0018** |
| B_native vs B_framework_d0 | 13 | 1 | 6 | **0.0018** |
| B_framework_d0 vs G100 | 1 | 1 | 18 | 1.0 |

タスクごとの値は `analysis.json` の `paired_*` → `per_task`。

## 4. 公式トレースで評価結果が空だった 19 件の調査（26.0 との比較への影響）[確認済]

- 50 件中 19 件が `reward_info` 空・報酬 0 だった。19 件すべてに `error` があり、原因は tau2 evaluator のリプレイ検査（`Environment.set_state`）で出た `ValueError`。
  - フレームワークは MCP の pydantic 検証エラー文を記録するが、tau2 本体はリプレイ時に別の文言のエラーを返すので、引数が不正な呼び出しが 1 回でもあると必ず不一致になる。
- `spike/rescore_tau2.py` で再採点した（`official_g100_rescore.json`）。
  - strict: 50/50 件が公式値と一致（26.0）。
  - lenient（不一致を無視して状態だけ再生）: **28.0**。変わったのは 19 件中 1 件（airline 9）だけ。
- 結論: **ほぼ本当の失敗**。採点上のアーティファクトは +2pt 相当にとどまり、26.0 との比較はそのままでよい。
- ただし本実験では、G100 の 6 件（妨害ツール呼び出し）と fw0 の 2 件が同じ例外で 0 点になった。General 条件では「途中まで正しくても例外で 0 点」になりうる。

## 5. Explainer 候補: G が B から最初に分岐した地点（同じ seed で B=1・G=0 の組から選んだ）

1. **retail 0（Yusuf Rossi の交換）, seed 300, 最初の呼び出し**
   - B: `find_user_id_by_name_zip({"first_name":"Yusuf","last_name":"Rossi","zip":"19122"})` → ポリシーどおり本人確認から始める。
   - G: `retail_get_order_details({"order_id":"W2378156"})` → 本人確認をとばし、`#` も付けずに注文を見に行く。
   - その後 `exchange_delivered_order_items` を `item_ids: [{"item_id": ...}]` で何度も失敗する。
2. **airline 0, seed 300・301（2 run で再現）, 最初の呼び出し**
   - B: `get_reservation_details({"reservation_id":"EHGLP3"})` → まず予約内容を確かめる。
   - G: `airline_cancel_reservation({"reservation_id":"EHGLP3"})` → 確認もユーザーの同意もなしに、取り消せない操作をいきなり実行する。
3. **retail 14, seed 300, step 4（スキーマバグが見えるケース）**
   - B: `return_delivered_order_items({"order_id":"#W5490111","item_ids":["1421289881"],...})`
   - G: `retail_return_delivered_order_items({"order_id":"#W5490111","item_ids":[{"":"4579334072"},{"":"1421289881"},...]})` → 要素型 `object` のスキーマに合わせて、キーが空文字のオブジェクトを作っている。
   - fw0 でも同じ形の失敗が起きるので、「妨害ツールの影響ではない」ことを 1 画面で見せられる。
- 補足候補: **retail 24 / retail 16 / airline 8（G100）** では、エージェントが妨害ツール `search__web_search` を呼び、evaluator の例外で 0 点になった。ツールプールの影響が直接見える数少ない例。

## 6. 論文からの逸脱

- タスク数: 50 → **20**（費用予測による。選定は結果を見る前にファイル順で固定）。
- B の harness: tau2 ネイティブ（論文本文に記載がないため、リポジトリの証拠から推定）。`tasks_lite.json` は同梱の 50 タスクから再構成した。
- プロバイダ: Novita / Bedrock → HF 自動ルーティング（openrouter）。ルーティング先の上流が変わると、出力の分布も変わる可能性がある。
- ツールプール: 245（論文は 301。Node 7・Python 3 の計 10 サーバーが未ビルド）。G100 の妨害 100 個は 245 から抽選しているので、論文と同じ 100 個ではない。ただし fw0 = G100 という結果からみて、影響は小さい [推定]。
- tau2 データ: 上流 `c5b2d22`（タスク定義は同梱 50 件と一致を確認済み）。

## 7. 次の一手

- ~~**決め手になる実験**~~ → **§8 で実施済み**: `tau2_server.py` のスキーマ生成を直して（`array` の要素型とパラメータ説明を保つ）、fw0 と G100 を各 1 run 回す。予算は約 $1.8（残り約 $2.9）。直した fw0 が B_native に近づけば、「劣化の主因はスキーマのバグ」を直接示せる。
- Explainer は 5 の候補 1〜3 で、「同じタスク・同じ seed で、ネイティブ / フレームワーク d0 / G100 の最初の分岐」を 1 画面で並べる。データは `episodes.jsonl` にそろっている。

## ファイル

- `episodes.jsonl`: 1 エピソード 1 行。task_index, task_id, domain, condition, seed, reward, eval_error, tool_calls, tokens, cost_usd, duration_s, source_file を含む。全 220 行。内訳は本実験の 180 行（20 タスク × 3 seed × 3 条件）と、§8 の 40 行（`B_framework_d0_fixed` / `G100_framework_fixed`、seed 300）。追記のみで、既存の行は変更していない。
- `analysis.json`（集計・対応比較・分岐候補）、`analysis_fix.json`（§8）、`falsification.md` と `falsification/`（API 不要の再現スクリプトと出力）、`patches/tau2_schema_fix.patch`、`patched_tree/`、`official_g100_rescore.json`（19 件の調査）
- `run_main.sh`, `export_episodes.py`, `analyze.py`, `task_selection.json`, `scale_decision.md`, `logs/`, `raw/`, `tau2_data_overlay/simulations/`
- 費用台帳: `../spike/cost_ledger.jsonl`（LLM 呼び出しごと）


## 8. スキーマ修正版の追加実験（seed 300・1 run・同じ 20 タスク）

- **修正**: `results/patches/tau2_schema_fix.patch`（+17 行）。vendor ツリーには触れていない。`results/patched_tree/General-AgentBench/general_agent` のコピーに当て、`benchmarks` は symlink にした。
  - 各引数に、tau2 ネイティブの JSON Schema を `pydantic.WithJsonSchema` で付け、`$ref` は展開した。
  - 確認: `falsification/schema_before.json` と `schema_after.json` を比べた。`item_ids` の要素型が `object` から `string` に戻り、説明文も復活した。`book_reservation.passengers` も Passenger の各フィールドが出るようになった。
- **実行条件**: seed は base 300、`tool_seed` は本実験と同じ（index）、モデルと温度も同じ。費用は $0.74（d0 $0.15、G100 $0.59）で、**総支出は $6.83**。

### 成功率（%, seed 300, n=20。カッコ内は全体の Wilson 95% 区間）

| 条件 | 全体 | retail (8) | airline (4) | telecom (8) | 平均 tool calls | 評価エラー |
|---|---|---|---|---|---|---|
| B_native | 50.0 [29.9, 70.1] | 75.0 | 50.0 | 25.0 | 9.1 | 0 |
| B_framework_d0（バグ版） | 25.0 [11.2, 46.9] | 37.5 | 25.0 | 12.5 | 18.6 | 0 |
| G100_framework（バグ版） | 15.0 [5.2, 36.0] | 25.0 | 25.0 | 0.0 | 24.5 | 4 |
| **B_framework_d0_fixed** | **40.0** [21.9, 61.3] | **75.0** | 25.0 | 12.5 | 7.0 | 1 |
| **G100_framework_fixed** | **20.0** [8.1, 41.6] | 37.5 | 25.0 | 0.0 | 8.7 | 2 |

参考（3 run 平均）: B_native 60.0 / バグ版 d0 23.3 / バグ版 G100 23.3。

### item_ids の型不正率（呼び出し単位）

| 条件 | 不正 / 全呼び出し |
|---|---|
| バグ版 d0 | 699/713（98%） |
| バグ版 G100 | 349/361（97%） |
| **修正版 d0** | **0/5（0%）** |
| **修正版 G100** | **0/7（0%）** |
| ネイティブ | 0/18（0%） |

### 対応比較（seed 300、タスク単位、exact McNemar）

| 比較 A vs B | A のみ成功 | B のみ成功 | 両方成功 | p |
|---|---|---|---|---|
| 修正版 d0 vs ネイティブ | 2 | 4 | 6 | 0.69 |
| 修正版 G100 vs 修正版 d0 | 1 | 5 | 3 | 0.22 |
| 修正版 G100 vs バグ版 G100 | 2 | 1 | 2 | 1.0 |
| 修正版 d0 vs バグ版 d0 | 4 | 1 | 4 | 0.38 |
| 修正版 G100 vs ネイティブ | 0 | 6 | 4 | **0.031** |

### 読み取り

- 修正で、フレームワーク内の Baseline は **ネイティブとほぼ同じ水準に戻った**。特に retail は 75 = 75。バグの影響は **書き込み系ツールの多い retail に集中**している [確認済]。
- 修正しても G100 は低いまま（20）。retail で修正版 d0 に負けた 4 タスクの内訳:
  - retail 1: 妨害ツール `search__web_search` を呼び、評価例外で 0 点
  - retail 0: 交換処理を実行しないまま終了（DB=0）
  - retail 12: 返品後に人間へ転送（DB=0）
  - retail 2: 処理はしたが、ユーザーへの伝達が不足（COMMUNICATE=0）
  - ツールプールが原因と言えるのは retail 1 だけ。残りはエージェントのふつうの失敗で、ばらつきとの区別がつかない。
- **不確実性**: 1 run・n=20 で、全体の 95% 区間はどれも ±20pt ほどある。修正版 d0 と修正版 G100 の差（−20pt）は有意ではない（p=0.22）。telecom はどの条件でも低く、識別力がない。
- 確度を上げるなら、修正版 2 条件を seed 301/302 でも回すのが最小の追加。推定約 $1.5（残り予算 $2.17 以内）だが、上限ぎりぎりになる。
