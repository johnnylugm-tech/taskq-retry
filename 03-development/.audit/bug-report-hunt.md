# Bug Hunt 報告（P4）

- 來源：`.methodology/bug_hunt_report.json`（git `fa9b691`，2026-12-02）
- 原始 48 筆，確認 33 筆，駁回 15 筆。
- 33 筆確認中有重複（同一根因被多個 lens 重複回報），合併後為 **21 個獨立問題**：高 6、中 10、低 5。
- 以下路徑除非另註，皆相對於 `03-development/src/`。

## 1. 摘要（模組 x 嚴重度，合併後獨立問題數）

| 模組 | 高 | 中 | 低 | 合計 |
|------|---:|---:|---:|---:|
| service/executor + api/routes_runs | 4 | 3 | 0 | 7 |
| service/runner | 1 | 0 | 0 | 1 |
| migrations（v3_split_results、env） | 1 | 1 | 1 | 3 |
| service/redaction | 0 | 2 | 0 | 2 |
| repository/session | 0 | 1 | 1 | 2 |
| config | 0 | 1 | 0 | 1 |
| models/task_result + repository/results | 0 | 1 | 0 | 1 |
| errors（T-17） | 0 | 1 | 0 | 1 |
| service/auth | 0 | 0 | 1 | 1 |
| service/rate_limit | 0 | 0 | 1 | 1 |
| app | 0 | 0 | 1 | 1 |
| **合計** | **6** | **10** | **5** | **21** |

高風險模組 `service.runner`、`repository.session`、`migrations.v3_split_results` 皆有確認問題。`service.auth` 只有 1 個低風險項。

## 2. 已確認 bug

### 高

**H1. v3 downgrade 靜默丟失多次 run 的結果（資料遺失）**
- 位置：`migrations/versions/v3_split_results.py:47-67`（UPDATE 在 :65）
- 問題：`_move_results_to_json` 逐列執行 `UPDATE tasks SET result_json=:p WHERE id=:t`。以 task_id 為鍵，同一 task 的多筆 result 互相覆蓋，只留最後一筆。N 次 run 會丟掉 N-1 筆，downgrade 仍回報成功。
- 證據：`api/routes_runs.py:55-56` 每次 POST /run 新增一列 `task_results`。`task_results.task_id` 只有非唯一索引（`v3_split_results.py:74-83`）。`tests/test_fr07.py:217-234` 每個 task 只種一筆，AC7.3 從未測到多 run 情境。
- 修復：偵測 `GROUP BY task_id HAVING COUNT(*)>1` 時 raise 中止；或把所有結果聚合成 JSON array 寫入 `result_json`。

**H2. 實際 run 路徑繞過 Executor，並行數與 graceful drain 全部失效（T-13）**
- 位置：`api/routes_runs.py:54-60`（呼叫在 :57）
- 問題：路由用 `asyncio.ensure_future(executor.execute(...))`，沒走 `Executor.submit()`。`Semaphore(max_concurrent)`（`service/executor.py:88,117`）與 TaskGroup 在 production 路徑上是死碼。N 個並行 /run 會產生 N 個子行程，`TASKQ_MAX_CONCURRENT` 完全無效。`_background` set（:20）也不被 `drain()` 等待。
- 證據：src 內 `.submit(` 零個 production 呼叫端（只有 tests）。`app.py:81,83,88` 建立並 drain 了從未收到工作的 Executor。
- 修復：改為 `request.app.state.executor.submit(run_id, task.command)`，移除 `_background`。

**H3. `communicate()` 無上限緩衝輸出，可記憶體耗盡（T-13）**
- 位置：`service/executor.py:61`
- 問題：`TAIL_BYTES=4096` 的截斷（:28-30、:72-73）發生在 `communicate()` 讀完全部輸出之後。`yes`、`cat /dev/zero` 能通過驗證（`service/validation.py:8` 只擋 NUL/CR/LF），在預設 300 秒 timeout（`config.py:32`）內即可 OOM。
- 修復：改為分塊讀取，只保留尾端 ring buffer，或設總位元組上限，超過就 kill 並標記 failed。

**H4. 空白或引號不成對的 command 逃過 `except OSError`，run 永遠卡在 running**
- 位置：`service/executor.py:54-58`
- 問題：`command=" "` 時 `shlex.split` 回傳 `[]`，`create_subprocess_exec()` 拋 `TypeError`。`command='"'` 時 `shlex.split` 拋 `ValueError`。兩者都不是 `OSError`。:47 已把狀態設為 running，例外落入孤兒 Future（`routes_runs.py:57`），終態從未寫入。
- 證據：`service/validation.py:8` 與 `api/schemas.py:19` 只有 `min_length=1`，空白與單引號可通過。已在 runtime 驗證 `shlex.split` 行為與例外繼承關係。
- 修復：在 try 之前先 `shlex.split`，空結果視為失敗，並捕捉 `(OSError, ValueError, TypeError)` 寫 failed；或在 `validate_command` 擋掉。

**H5. 狀態機缺 `pending -> interrupted`，drain 時排隊中的 run 無法被標記**
- 位置：`service/runner.py:10-13`
- 問題：`_TRANSITIONS` 只允許 `pending->running`。信號量排隊中的 run 仍為 pending，drain 逾時被取消（`executor.py:130-132`）時，轉成 interrupted 會被 `is_transition_allowed`（`runner.py:18`）拒絕。
- 修復：`"pending": {"running", "interrupted"}`。

**H6. 缺少 `TASKQ_TASK_TIMEOUT` 環境變數時，每個 run 都卡在 running 且 KeyError 被吞掉**
- 位置：`api/routes_runs.py:57-59`，對應 `service/executor.py:47-49`
- 問題：路由呼叫 `executor.execute` 時沒帶 timeout，`execute` 在 :47 先寫 running，之後在 :48-49 讀取 timeout 時失敗，例外只存在孤兒 Future 內。
- 修復：走 `executor.submit(...)`（會帶入 `config.task_timeout()`），或明確傳 `timeout=config.task_timeout()`。與 H2 同一處修改可一併解決。
- 備註：此筆原始紀錄沒有 `description` 欄位，上述說明依 title、fix 與 evidence 整理，修復前建議再讀一次 :47-49 確認。

### 中

**M1. 一筆壞資料讓 v3 upgrade 整體中止**
- 位置：`migrations/versions/v3_split_results.py:30-35`
- 問題：`json.loads`（:32）與 `datetime.fromisoformat`（:35）未保護。`result_json` 是自由文字欄位（`v1_initial.py:23`），空字串或壞 JSON 會讓整個 upgrade 失敗。
- 修復：逐列 try/except，記 warning 並跳過或隔離。信心低。

**M2. 數值設定接受 inf/nan**
- 位置：`config.py:10-32`
- 問題：`TASKQ_TASK_TIMEOUT=inf` 使 `asyncio.wait_for(..., inf)`（`executor.py:61`）永不逾時。`TASKQ_RATE_PER_SEC=nan` 繞過 `middleware.py:25` 的 `<=0` 檢查。
- 修復：getter 加 `math.isfinite` 與範圍檢查，比照 `port()`（:86-93）。信心低。

**M3. 連線池耗盡變成 30 秒卡住後回 500，不是快速 503（T-10）**
- 位置：`repository/session.py:20-25`
- 問題：`sqlalchemy.exc.TimeoutError` 不是 `OperationalError` 子類（已驗證），`app.py:91` 的 503 handler 接不到，落入 `error_handlers.py:19-22` 回 500。
- 修復：加 handler 映射 pool `TimeoutError` 為 503，並設短的 `pool_timeout` 與明確的 `max_overflow`。

**M4. 關機時進行中的 run 不會被標為 interrupted**
- 位置：`service/executor.py:68-71`
- 問題：live 路徑的 CancelledError 只 kill 行程並 re-raise，不寫狀態。`app.py:83-84` 的 `drain()` 沒等待這些 task 就 `engine.dispose()`。
- 修復：由 Executor 持有所有 run（同 H2）；`engine.dispose()` 必須在 drain 完成後。

**M5. timeout 或取消只 kill 直接子行程，孫行程成為孤兒（T-12/T-13）**
- 位置：`service/executor.py:54,64-70`
- 問題：未使用 `start_new_session` 或 process group，src 內無 `killpg`（已 grep 確認）。
- 修復：`start_new_session=True`，並用 `os.killpg(os.getpgid(proc.pid), SIGKILL)`，處理 `ProcessLookupError`。

**M6. 終態 `_set_status` 失敗被吞掉，run 永遠卡 running**
- 位置：`service/executor.py:72-75`
- 問題：終態寫入沒有保護，`_job` 的 broad except（:106-113）只記 log。
- 修復：重試，最終失敗時盡力寫入 failed 或 interrupted。

**M7. `Bearer\s+\S+` 跨行匹配，吃掉下一行無關內容**
- 位置：`service/redaction.py:9-16`（:11 的 `[^\n]*` 擋不住 `\s` 內含的換行）
- 修復：改成 `Bearer[ \t]+\S+`。

**M8. 未涵蓋 `postgresql+psycopg2://` 等帶 driver 的 DSN，密碼不被遮罩**
- 位置：`service/redaction.py:9,16,21`
- 證據：`app.py:37,40,48` 將 `redact_inline` 掛到 log formatter，`app.py:77` 的 `TASKQ_DB_URL` 可能含 driver。
- 修復：`postgres(?:ql)?(?:\+[a-z0-9]+)?://\S+`。

**M9. `finished_at` 在 run 建立時就被預設為當下時間**
- 位置：`models/task_result.py:29`；`repository/results.py:24-28`
- 問題：pending/running 的 run 回報假的完成時間，`list_for_task` 的 `order_by finished_at.desc()`（`results.py:27`）排序也因此失真。
- 修復：欄位改為 nullable 且不設預設值，由終態寫入。需連動 migration 與 H1 的 downgrade 處理，修改時要一併確認。

**M10. correlation_id 僅以 WARNING 記錄，`TASKQ_LOG_LEVEL=ERROR` 時審計連結消失（T-17）**
- 位置：`errors.py:31-33`
- 證據：`app.py:68` 以 `config.log_level()` 設定 logger 層級，`config.py:56-58` 接受 ERROR。
- 修復：改以與該錯誤相同的嚴重度記錄（5xx 用 error）。

### 低

- **L1. `TASKQ_DB_POOL_SIZE=0` 使連線池無上限（T-10）**：`repository/session.py:23-25`，`config.py:15-17` 無範圍檢查。已實測 `pool_size=0` 與 `-1` 被接受。修復：在 `config.db_pool_size()` 拒絕 <1。
- **L2. 限流 token 先於 scope 檢查被扣除**：`service/auth.py:45-52`，`rate_limit.py:50` 已 commit。read key 反覆打 admin 路由（`routes_tasks.py:42`）會耗盡自己的 bucket，且 429 會遮蔽 403。僅影響該 key 自身，SPEC 未規定順序，修復屬可選（把 scope 檢查移到 consume 之前）。
- **L3. 限流使用 wall-clock，時鐘向前跳會補滿 bucket（T-05）**：`service/rate_limit.py:44-49`。bucket 狀態需跨重啟持久化，不能直接換 monotonic。修復：`elapsed = min(max(0, now - refilled_at), burst/rate)`。
- **L4. migrations offline 模式缺少 `url is None` 檢查**：`migrations/env.py:11-17`，online 分支有檢查，offline 沒有。
- **L5. 未預期例外的 500 回應沒有 CORS header**：`app.py:90-94`，`error_handlers.py:19-22`。瀏覽器端會看到 CORS 錯誤而不是 500。

## 3. 已駁回（15 筆，每筆一行）

1. `service/auth.py#2`：限流先於 scope 是以 key 為單位的自我影響，屬可接受設計，SPEC 未規定順序（與 L2 同主題，該筆保留為低）。
2. `service/redaction#3`：區分大小寫的 token=/Bearer 與 `SPEC.md:210` 的 NFR-04 pattern 一致，非實作缺陷。
3. `service/redaction.py#1`：洩漏路徑屬實，但 pattern 是 SPEC 規定範圍的忠實實作，遮蔽範圍超出規格，不算 code defect。
4. `service/rate_limit.py#4`：令牌桶不管並行是事實，但屬設計範圍之外的負載削減議題，非此模組缺陷。
5. `service/auth.py#3`（T-01）：缺少或偽造 X-API-Key 會回 401，緩解有效（`auth.py:39-44`）。
6. `service/auth.py#4`（T-02）：`revoked_at IS NULL` 過濾已排除撤銷金鑰（`repository/api_keys.py:22`）。
7. `service/auth.py#5`（T-03）：對 SHA-256 摘要做常數時間比較，緩解有效（`auth.py:43`）。
8. `api/deps.py#1`（T-04）：scope 階層在單一 dependency 內先於資源查詢強制執行（`auth.py:51`）。
9. `api/middleware.py#1`（T-06）：CORS 預設全拒絕且精確比對（`middleware.py:38-46`）。
10. `repository/tasks.py#1`（T-07）：全參數化查詢，無字串拼接 SQL（`tasks.py:30-36`）。
11. `repository/api_keys.py#1`（T-08）：只存 SHA-256 摘要，明文不落地（`models/api_key.py:21`）。
12. `repository/session.py#4`（T-10）：session 於 finally 關閉並 rollback，緩解成立；殘餘缺口已由 M3、L1 涵蓋。
13. `service/executor.py#T-11`：全程使用 exec 而非 shell，注入被阻擋（`executor.py:54-56`）；空 command 的殘餘問題另列為 H4。
14. `api/error_handlers.py#1`（T-14）：500 回應內容固定，不洩漏內部資訊（`errors.py:51`）。
15. `config.py#T-16`：宣告的 masked-repr 實作缺失，但洩漏已被 SQLAlchemy 內建遮罩擋下（`app.py:37,40,77`）。

## 4. 修復優先序

1. **H2 + H6 + M4**：同一處修改（`routes_runs.py:57` 改走 `executor.submit`）。恢復並行上限、drain、timeout 注入。
2. **H3、H4、M6**：同在 `executor.py`，且 H4 的 run 卡死與 M6 同為終態寫入問題，可一起處理。
3. **H5**：一行修改，與 H2 一起上線，否則 drain 仍會卡住 pending 的 run。
4. **H1 + M9**：migration 資料遺失，在任何生產 downgrade 前必須先處理。M9 動到 schema，需與 H1 一起設計。
5. **M5、M3、M7、M8、M10、M2、M1**：依影響面排序，M7/M8 修改只在 regex，風險低。
6. **L1-L5**：可排入後續清理。

## 5. 方法

- 範圍：`.methodology/bug_hunt_targets.json` 清單中的 45 個檔案，lens 為 threat-model、correctness、concurrency、resilience、general。
- 流程：各 lens 對目標模組進行對抗式尋找，產生 48 筆候選，再逐筆做 refute 與 confirm 驗證。確認需附 `file:line` 證據與可重現情境，部分以 runtime 實測（`shlex.split`、例外繼承、`min(20.0, nan)`、`pool_size=0`）。
- 本報告的合併方式：以根因與位置相同者合併為一個獨立問題。計數與嚴重度以原始紀錄為準，合併時取同組內最高嚴重度。
- 限制：多數發現靜態推導加局部實測，未跑完整整合測試重現。H6 與 L2、L3、M1、M2 的信心標示為低，需修復前再次確認。
