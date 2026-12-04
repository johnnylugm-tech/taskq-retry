# Bug Hunt 報告（P4）

- 來源：`.methodology/bug_hunt_report.json`（git `3c0f4f3`，產生於 2026-12-04T04:50Z）
- Lens：threat-model / correctness / concurrency / resilience / general
- 原始 38 筆：確認 24 筆（高 2、中 12、低 10），駁回 14 筆。
- 多個 lens 對同一根因重複回報，合併後為 **17 個獨立問題**：高 1、中 10、低 6（合併時取最高嚴重度）。
- 所有確認項目 resolution 皆為 `open`。
- 行號已對照目前原始碼（`3c0f4f3`）核對；路徑除非另註，皆相對於 `03-development/src/taskq_api/`。

## 1. 摘要（模組 x 嚴重度，合併後獨立問題數；括號內為原始筆數）

| 模組 | 高 | 中 | 低 | 小計 |
|------|----|----|----|------|
| service/executor.py | 1 (2) | 4 (4) | 1 (1) | 6 (7) |
| service/redaction.py | – | 1 (1) | – | 1 (1) |
| service/auth.py | – | – | 1 (2) | 1 (2) |
| service/rate_limit.py | – | – | 1 (3) | 1 (3) |
| repository/session.py | – | 1 (1) | 1 (2) | 2 (3) |
| repository/results.py | – | – | 1 (1) | 1 (1) |
| models/task_result.py | – | 1 (2) | – | 1 (2) |
| api/schemas.py | – | 1 (2) | – | 1 (2) |
| api/routes_runs.py | – | – | 1 (1) | 1 (1) |
| api/error_handlers.py / errors.py | – | 1 (1) | – | 1 (1) |
| config.py | – | 1 (1) | – | 1 (1) |
| **合計** | **1 (2)** | **10 (12)** | **6 (10)** | **17 (24)** |

## 2. 確認的 Bug

### 高

**H1. 逾時/取消時 process group 查詢發生在 leader 被回收之後，孫行程成為孤兒（T-12/T-13）**
來源：`service/executor#3`（concurrency）、`service/executor#4`（threat-model）
- 位置：`service/executor.py:70-77`（`_kill_process_group`）、`:116`、`:120`
- 問題：`pgid = os.getpgid(proc.pid)`（`:71`）在 kill 當下才查詢。指令如 `sh -c 'sleep 30 &'`：shell 立即結束並被 child watcher 回收，背景 `sleep` 持有 pipe 寫端使 `_collect_output` 等不到 EOF → `wait_for` 逾時 → `getpgid` 拋 `ProcessLookupError`，被 `:76-77` 吞掉，`os.killpg`（`:75`）從未執行，孫行程存活。
- 證據：`executor.py:107` `start_new_session=True` 使 pgid == pid；`:57-58` gather 等 EOF 後才 `proc.wait()`；Python 3.11.15 預設 ThreadedChildWatcher。
- 註：`executor#4` 的證據（「未使用 start_new_session / killpg」，引用 `:85-87`、`:96-97`）與目前程式碼不符，屬舊版程式碼的描述；目前程式碼已有 process group，但 H1 的競態仍使其失效。兩筆合併。
- 修正：spawn 後立即保存 `pgid = proc.pid`（start_new_session 下即為 group id），kill 時直接 `os.killpg(saved_pgid, SIGKILL)`，不在 kill 時查 `getpgid`。測試需以會 fork 背景子行程的指令驗證孫行程被殺。

### 中

**M1. `redact()` 會吞掉 `Bearer` 結尾行的下一行**（`service.redaction#1`）
- 位置：`service/redaction.py:10`、`:12`、`:17`
- 問題：`Bearer\s+\S+` 中 `\s` 可匹配 `\n`，跨行匹配後兩行一起被換成 `[REDACTED]`。
- 證據：runtime `redact('Auth scheme is Bearer\nResult: success 42\ntail')` → `'[REDACTED]\ntail'`。
- 修正：改為 `Bearer[ \t]+\S+`，或逐行 redact。

**M2. 逾時路徑持久化空的 stdout_tail/stderr_tail**（`service/executor#1`）
- 位置：`service/executor.py:98`、`:112`、`:115-118`、`:123-126`
- 問題：`out/err` 只在成功路徑（`:112`）賦值；逾時時 `_read_tail_stream` 的 buffer 隨 task 取消丟失，寫入空字串。
- 證據：`sh -c 'echo partial-progress; sleep 60'`、timeout=1.0 → status=timeout、stdout_tail 為空；SPEC 列 stdout_tail 為結果欄位。
- 修正：讓 tail buffer 可由呼叫端取得（共享 bytearray），逾時 kill 後仍寫入已收集內容。

**M3. 先截斷再 redact，跨越 4096-byte 邊界的 secret 片段外洩**（`service/executor#2`）
- 位置：`service/executor.py:29-31`、`:48`
- 問題：`token=` 前綴落在截斷點之前、值落在之後時，tail 中只剩值，regex 不匹配。
- 證據：`redaction.py:12` 行錨定 regex 需字面前綴；NFR-04 要求持久化前遮蔽。
- 修正：先對完整解碼內容 redact，再保留最後 TAIL_BYTES；或擴大保留窗口/處理邊界。

**M4. 收集輸出時非 Timeout/Cancel 例外會洩漏子行程並使 run 卡在 running**（`service/executor.py#1`）
- 位置：`service/executor.py:110-126`
- 問題：內層 try 只處理 `TimeoutError`/`CancelledError`；終態 `_set_status`（`:123`）不在 finally，任何其他例外跳過 kill 與狀態寫入。
- 證據：`:43` `stream.read`、`:58` `proc.wait` 可拋其他例外；`:94` 已設 running，無後續修正路徑。
- 修正：以 `except BaseException` 或 `finally` 確保 `_kill_process_group` + `proc.wait()`，並寫入 failed 終態。

**M5. Semaphore 只限制子行程數，不限制排隊的 coroutine（T-13 部分未緩解）**（`taskq_api/service/executor.py#1`）
- 位置：`service/executor.py:150-159`、`:172`
- 問題：`submit()` 每次無條件 `create_task` 並加入無上限的 `self._jobs`；semaphore 在 `run()` 內才取得。
- 證據：`api/routes_runs.py:59` 每次 POST 呼叫 submit；預設 4 槽 x 300s 逾時，排隊可無限增長。
- 修正：限制待執行佇列深度（超過時回 429/503），或改用有界 `asyncio.Queue` + 固定 worker。

**M6. `?status=` 過濾器使用錯誤的狀態集合**（`api/schemas.py#1`、`api/routes_tasks#1`）
- 位置：`api/schemas.py:13`；使用於 `api/routes_tasks.py:34`
- 問題：`Literal["pending","running","succeeded","failed"]`；實際狀態為 `done/failed/timeout/interrupted`。`?status=done`/`timeout`/`interrupted` 回 422，`succeeded` 永遠查不到。
- 證據：`service/runner.py:13-16` `_TRANSITIONS`；`service/executor.py:114`、`:118`；`succeeded` 在原始碼中只出現於 `schemas.py:13`。
- 修正：改為 `Literal["pending","running","done","failed","timeout","interrupted"]`。

**M7. `finished_at` 預設為建立時間，未完成的 run 回報假完成時間**（`models/task_result.py#1`、`api.routes_runs#1`）
- 位置：`models/task_result.py:30`；呈現於 `api/routes_runs.py:40`、`:68`
- 問題：`Mapped[datetime]`（NOT NULL）且 `default=_now`；`repository/results.py:12-17` 插入 pending 列即填入。API 契約宣告 `Optional[datetime] = None`。
- 證據：`service/executor.py:94`（running 轉移不寫 finished_at）、`:126`、`:165` 才寫真實值；`results.py:28` 依 finished_at 排序也受影響。
- 修正：`Mapped[Optional[datetime]] = mapped_column(DateTime)`，移除 default；需同步 migration 與排序（NULL 排序位置）。

**M8. 連線池耗盡表現為 30 秒卡住後 HTTP 500，而非 503**（`repository/session.py#2`）
- 位置：`repository/session.py:20`、`:25`；`app.py:91`
- 問題：503 handler 只綁 `OperationalError`；QueuePool 取連線逾時拋 `sqlalchemy.exc.TimeoutError`（非其子類）→ 落到通用 500 handler。未設 `pool_timeout`，預設等 30 秒。
- 證據：runtime `issubclass(sqlalchemy.exc.TimeoutError, OperationalError) == False`（SQLAlchemy 2.1.4）。
- 修正：`DbUnavailableError` 擴為含 `TimeoutError` 的 tuple 並註冊 handler；設定短 `pool_timeout` 與明確 `max_overflow`。

**M9. 數值設定接受 `inf`/`nan`**（`config#1`）
- 位置：`config.py:10-12`、`:20-22`、`:30-32`
- 問題：`float()` 接受 `inf`/`nan`，無有限性檢查（對比 `port()` 有驗證）。`TASKQ_TASK_TIMEOUT=inf` 使 `wait_for` 永不逾時；`TASKQ_RATE_PER_SEC=nan` 繞過 `api/middleware.py` 的 `<=0` 檢查。
- 證據：`min(20.0, nan) == 20.0` 使 refill 恆為滿桶（`service/rate_limit.py:24`）。
- 修正：getter 內 `math.isfinite` 與範圍檢查，啟動時 fail-fast。

**M10. Correlation id 未寫入 traceback 日誌，500 無法對應伺服器端例外（T-17）**
- 位置：`api/error_handlers.py:20-23`；`errors.py:33-34`
- 問題：traceback 由 `error_handlers.py:22` 記錄，不含 correlation id；`errors.py:33` 在組回應時才產生新 uuid，只記在另一條 warning。
- 證據：`app.py` `_JsonFormatter` 只輸出 ts/level/logger/message/exc；無 contextvar/request.state 的 request id。
- 修正：request 範圍內建立單一 correlation id（middleware + contextvar），`_unexpected` 與 `_problem` 共用。

### 低

**L1. `TASKQ_DB_POOL_SIZE` 未驗證，0 代表無上限連線池**（`repository/session.py#1`、`#3`）
- 位置：`repository/session.py:25`；`config.py:15-17`
- 修正：`db_pool_size()` 拒絕 `<1`，並設定明確 `max_overflow`。

**L2. Rate-limit token 在 scope 檢查前扣除並 commit，403 被遮蔽為 429**（`service/auth.py#1`、`#2`）
- 位置：`service/auth.py:47`（consume）先於 `:52`（`_allows`）；`service/rate_limit.py:48-50` commit。
- 證據：read-scope key 打 write 路由 burst+1 次後，合法 read 請求也被 429。
- 修正：先做 `_allows` 檢查再 consume。

**L3. Token bucket 使用 wall clock，時鐘前跳立即補滿（T-05）**（`service/rate_limit.py#1`、`#2`、`#3`）
- 位置：`service/rate_limit.py:44`、`:46`
- 問題：`max(0.0, ...)` 只防後跳；`refilled_at` 須跨重啟持久化，無法直接改 monotonic。
- 修正：`elapsed = min(max(0.0, now - refilled_at), rate_burst / rate_per_sec)`。

**L4. 預設逾時分支直接讀 `os.environ[...]`，未設定時 KeyError 並使 run 卡在 running**（`service/executor.py#2`）
- 位置：`service/executor.py:95-96`
- 可達性：正式呼叫端都傳 float（`:176`、`api/routes_runs.py:59`），僅 `timeout=None` 合約路徑觸發。
- 修正：改用 `config.task_timeout()`。

**L5. async `run_task` 內執行同步 DB commit，阻塞 executor 的 event loop**（`api.routes_runs#2`）
- 位置：`api/routes_runs.py:51-60`；`repository/results.py:16`
- 修正：DB 寫入移至 threadpool（`run_in_threadpool`），loop 上只保留 `submit`。

**L6. `list_for_task` 無 LIMIT，run 歷史可無上限載入**（`repository/results.py#1`）
- 位置：`repository/results.py:25-29`；`api/routes_runs.py:68`
- 修正：加 `limit` 與分頁（比照 `repository/tasks.list_page` 的 `le=200`）。

## 3. 駁回的發現（14）

| ID | 結論（一行） |
|----|--------------|
| service/auth.py#3 | T-01 成立：缺少/偽造 key 一律 401（`service/auth.py:40-45`）。 |
| service/auth.py#4 | T-02 成立：`revoked_at IS NULL` 過濾已撤銷 key（`repository/api_keys.py:23`）。 |
| service/auth.py#5 | T-03 成立：SHA-256 + 精確查詢 + `compare_digest`，無計時旁通道（`service/auth.py:44`）。 |
| api/deps.py#1 | T-04 成立：scope 檢查在 handler 前，403 不洩漏存在性（`service/auth.py:51-52`）。 |
| service/rate_limit.py#4 | 規格為限制速率而非併發；read-before-decide 為有狀態限流器的必然，屬強化建議。 |
| api/middleware.py#1 | T-06 成立：CORS 預設不安裝、拒絕 `*`（`api/middleware.py:39-40,47`；`config.py:46-47`）。 |
| repository/tasks.py#1 | T-07 成立：status/cursor 皆綁定參數，LIMIT 經 `int()` 強轉（`repository/tasks.py:33-37`）。 |
| repository/api_keys.py#1 | T-08 成立：只存 256-bit key 的 SHA-256（`models/api_key.py:21`）。 |
| migrations/v3_split_results.py#1 | T-09 成立：up/down round-trip 無資料遺失（`migrations/versions/v3_split_results.py:64,70-74`）。 |
| repository/session.py#4 | T-10 主要緩解成立（`session.py:40-44` 必定歸還連線）；殘餘問題已列於 M8/L1。 |
| service/executor.py (T-11) | 無 shell：`shlex.split` + `create_subprocess_exec`（`service/executor.py:101-107`）。 |
| api/error_handlers.py (T-14) | 500 回應只含固定 detail，例外細節只進日誌（`error_handlers.py:22-23`；`errors.py:52`）。 |
| service/redaction (T-15) | 只涵蓋 postgres URL 與 SPEC NFR-04 指定 regex 完全一致，屬規格範圍而非程式錯誤。 |
| config.py (T-16) | config.py 無宣告的 masked repr，但 DB URL 沒有任何日誌/回應路徑，攻擊不成立。 |

## 4. 修正優先順序

1. **H1**（孤兒行程，T-12/T-13 安全緩解失效）。
2. **M1、M3**（redaction：一個刪掉合法輸出，一個漏遮 secret，NFR-04）。
3. **M4、M2**（executor 例外/逾時路徑：行程洩漏、run 卡 running、輸出遺失）。
4. **M6、M7**（API 契約錯誤：status 過濾 422、假 finished_at；M7 需 migration）。
5. **M5、M8、M9**（DoS/降級：排隊無上限、池耗盡 500、inf/nan 設定），可與 L1、L3 一起處理。
6. **M10**（可追蹤性 T-17）。
7. **L2、L4、L5、L6**。

## 5. 方法

- 範圍：`bug_hunt_targets.json` 列出的 45 個非測試原始檔（`03-development/src/`，含 migrations）。
- 每個目標依 5 個 lens（threat-model、correctness、concurrency、resilience、general）尋找問題，產生 38 筆原始發現。
- 每筆發現經驗證步驟：嘗試反駁（refute），反駁失敗且證據可對應到程式碼行號者標為確認；24 筆確認、14 筆駁回。
- 本報告依根因合併重複發現，並以 `3c0f4f3` 原始碼重新核對行號；發現 `service/executor#4` 的證據描述與目前程式碼不符（見 H1 註）。
