# Bug Hunt 報告（P4）

- 來源：`.methodology/bug_hunt_report.json`（git `5849501`，產生於 2026-12-03T16:19Z）
- 原始 36 筆：確認 22 筆，駁回 14 筆。確認的 22 筆按原始嚴重度分：高 2、中 10、低 10。
- 多個 lens 對同一根因重複回報，合併後為 **14 個獨立問題**：高 1、中 7、低 6。合併時取最高嚴重度。
- 所有確認項目 resolution 皆為 `open`（尚未修復）。
- 路徑除非另註，皆相對於 `03-development/src/taskq_api/`。

## 1. 摘要（模組 x 嚴重度，合併後的獨立問題數）

| 模組 | 高 | 中 | 低 | 合計 |
|------|---:|---:|---:|---:|
| service/executor | 1 | 1 | 1 | 3 |
| repository/session（含 config pool size） | 0 | 1 | 1 | 2 |
| config | 0 | 1 | 0 | 1 |
| service/redaction | 0 | 1 | 0 | 1 |
| models/task_result + api/routes_runs | 0 | 1 | 0 | 1 |
| api/schemas + api/routes_tasks | 0 | 1 | 0 | 1 |
| api/error_handlers + errors | 0 | 1 | 0 | 1 |
| service/auth | 0 | 0 | 1 | 1 |
| service/rate_limit | 0 | 0 | 1 | 1 |
| api/routes_runs | 0 | 0 | 1 | 1 |
| repository/results | 0 | 0 | 1 | 1 |
| **合計** | **1** | **7** | **6** | **14** |

## 2. 已確認的問題

### 高

**H1. timeout/cancel 只殺直接子程序，孫程序變成孤兒（T-12/T-13）**
（來源：`service/executor#1`、`service/executor.execute#1`、`service/executor#3`）
- 位置：`service/executor.py:85-87`（spawn）、`:95-102`（timeout 與 cancel 分支）
- 問題：`create_subprocess_exec` 沒有帶 `start_new_session`，`proc.kill()` 只對單一 PID 送訊號。像 `bash -c 'sleep 300 &'` 或 Python 用 `Popen` 開出長駐子程序這類命令，逾時後孫程序會一直活著。semaphore 名額照樣被釋放，所以重複提交可以累積任意數量的孤兒程序，T-13 的並行上限因此失效。
- 證據：在 src/ grep `start_new_session|killpg|getpgid|setsid|preexec_fn`，沒有任何結果。現有測試 `tests/test_fr08.py:275-294` 只跑沒有子程序的 `sleep 60`，`:37-48`、`:81-82` 也只追蹤直接子程序。
- 修正：spawn 時加 `start_new_session=True`；逾時或取消時改用 `os.killpg(os.getpgid(proc.pid), SIGKILL)`（包在 `ProcessLookupError` 防護裡）再 `await proc.wait()`。補一個會 fork 孫程序的 T-12 測試。

### 中

**M1. semaphore 只限制子程序數量，沒有限制排隊的 coroutine（T-13）**（`service/executor.py#1`）
- 位置：`service/executor.py:130-158`
- 問題：`submit()` 在 `:137` 無條件執行 `create_task`，`:138` 加入 `self._jobs`。`:152` 的 `async with self._sem` 只限制正在執行的子程序。排隊等待的 asyncio Task 沒有上限，記憶體會無限成長。
- 證據：`api/routes_runs.py:59` 每個請求都直接呼叫 `submit()` 並回 202；`service/rate_limit.py:41-53` 只限制速率，不限制排隊深度。
- 修正：在入口處做 backpressure，例如用有限容量的 `asyncio.Queue` 搭配固定數量的 worker，滿了就回 429/503；或在 `submit()` 先取得 semaphore 再 `create_task`。

**M2. 某行以 `Bearer` 結尾時，`redact()` 會吞掉下一行正常內容**（`service.redaction#1`）
- 位置：`service/redaction.py:10`、`:12`、`:15-17`
- 問題：`Bearer\s+\S+` 裡的 `\s` 會匹配 `\n`，一個 match 因此跨到下一行，`_SECRET_LINE.sub` 把兩行一起換成 `[REDACTED]`。
- 證據：runtime 實測 `redact('Auth scheme is Bearer\nResult: success 42\ntail')` 得到 `'[REDACTED]\ntail'`。呼叫端在 `service/executor.py:28-30`。
- 修正：改成 `Bearer[ \t]+\S+`，或者逐行 redact。

**M3. 未完成的 run 回傳非 null 的 `finished_at`**（`models/task_result.py#1`、`api.routes_runs#1`）
- 位置：`models/task_result.py:30`
- 問題：`finished_at: Mapped[datetime]`（NOT NULL）加上 `default=_now`，pending 的 row 在 insert 時（`repository/results.py:12-17`）就被寫入建立時間。`GET /v1/tasks/{id}/runs` 對 pending/running 的 run 也會回傳 finished_at，與 `api/routes_runs.py:40` 宣告的 `Optional = None` 不一致。另外 `results.py:28` 用 finished_at 排序，也會受影響。
- 證據：`service/executor.py:75` 切到 running 時不設 finished_at，只有 `:106`、`:145` 在終態才寫入。
- 修正：改成 `Mapped[Optional[datetime]] = mapped_column(DateTime)`，拿掉 default。需要搭配 migration。

**M4. `TaskStatus` 用錯狀態詞彙，有效的 filter 會被 422 拒絕**（`api/schemas.py#1`、`api/routes_tasks#1`）
- 位置：`api/schemas.py:13`，使用處在 `api/routes_tasks.py:34-35`
- 問題：Literal 是 `pending/running/succeeded/failed`。實際存入的狀態是 `done/failed/timeout/interrupted`（`service/runner.py:13-16`、`service/executor.py:94,98,145`）。所以 `?status=done|timeout|interrupted` 都回 422，而 `succeeded` 這個值永遠查不到資料。
- 證據：整個 src 裡 `succeeded` 只出現在 `schemas.py:13`；SPEC.md:95-97 定義的狀態機是 `pending → running → done|failed|timeout`。
- 修正：與 `runner._TRANSITIONS` 對齊：`Literal["pending","running","done","failed","timeout","interrupted"]`。

**M5. 連線池耗盡時卡 30 秒後回 500，而不是快速回 503（T-10）**（`repository/session.py#2`）
- 位置：`repository/session.py:20`、`:25`
- 問題：`DbUnavailableError = OperationalError`，handler 只註冊了這一種（`app.py:91`）。QueuePool 耗盡時丟的是 `sqlalchemy.exc.TimeoutError`，它不是 OperationalError 的子類別，因此會落到 `api/error_handlers.py:19-22`，等 `pool_timeout` 預設 30 秒後回 500。
- 證據：在 SQLAlchemy 2.1.4 實測 `issubclass(TimeoutError, OperationalError) == False`；src 裡沒有任何針對 TimeoutError 的 handler。
- 修正：把 pool `TimeoutError` 對應到 `service_unavailable`，並在 `create_engine` 明確設定較短的 `pool_timeout` 與 `max_overflow`。

**M6. 數值型 config 接受 `inf`/`nan`，會讓 task timeout 失效（confidence low）**（`config#1`）
- 位置：`config.py:10-12`、`:20-22`、`:30-32`
- 問題：`rate_per_sec()`、`task_timeout()`、`drain_timeout()` 直接用 `float()` 解析，沒有檢查是否為有限值。`TASKQ_TASK_TIMEOUT=inf` 會讓 `service/executor.py` 的 `asyncio.wait_for(..., inf)` 永遠不會逾時。`TASKQ_RATE_PER_SEC=nan` 可以繞過 `api/middleware.py:23-26` 的 `<=0` 檢查。
- 證據：對照 `config.py:86-93` 的 `port()` 有做範圍驗證；runtime 實測 `min(20.0, nan) == 20.0`。
- 修正：仿照 `port()`，用 `math.isfinite` 檢查並驗證範圍，不合法時直接丟 ValueError。

**M7. 500 回應的 correlation id 與伺服器端 traceback 對不起來（T-17）**（`taskq_api.api.error_handlers / taskq_api.errors#1`）
- 位置：`api/error_handlers.py:20-23`、`errors.py:33-34`
- 問題：`_problem` 在組回應時才產生新的 uuid4，只寫進一行不帶 exc_info 的 warning log。traceback 由 `error_handlers.py:22` 另外記錄，裡面沒有 correlation id，客戶端拿到的 id 無法追到對應的例外。
- 證據：`app.py:30-42` 的 `_JsonFormatter` 不輸出 correlation 欄位；grep `contextvar|request.state|request_id` 沒有任何結果；SAD.md:664、679。
- 修正：每個請求產生一個 correlation id，放進 middleware 與 contextvar，同時給 `_unexpected` 和 `_problem` 共用，並由 log formatter 輸出成結構化欄位。

### 低

**L1. `TASKQ_DB_POOL_SIZE` 沒驗證，設成 0 會變成無上限連線池（T-10）**（`repository/session.py#1`、`#3`）
- 位置：`repository/session.py:23-25`，來源在 `config.py:15-17`
- 問題：`int()` 之後沒有檢查範圍。QueuePool 的 `pool_size=0` 等於 `max_overflow=-1`，也就是不限連線數。觸發條件是 operator 自己設定的 env。
- 證據：`.venv/.../sqlalchemy/pool/impl.py:92,137`；`app.py:77`、`__main__.py:36`。
- 修正：`db_pool_size()` 遇到小於 1 的值就拒絕，並明確設定 `max_overflow`。

**L2. 權限不足的請求也會扣 rate-limit token，可能回 429 而不是 403**（`service/auth.py#1`、`#2`）
- 位置：`service/auth.py:46-53`
- 問題：`rate_limit.consume`（`:47`，會在 `rate_limit.py:50` commit）在 scope 檢查（`:51-52`）之前執行。read key 打 write/admin 路由會耗掉自己的 bucket，之後連合法的請求也會被 429。
- 證據：`tests/test_fr05.py:215` 只測了「401 不扣 token」，沒有 403 的對應測試。
- 修正：把 `_allows` 的檢查與 403 移到 `consume` 之前。

**L3. 往前跳的牆鐘會讓 token bucket 瞬間補滿（T-05）**（`service/rate_limit.py#1`、`#2`、`#3`）
- 位置：`service/rate_limit.py:44-49`
- 問題：使用 `time.time()`，`:46` 的 `max(0.0, ...)` 只擋往回跳的情況。NTP step 或 VM 時鐘校正往前跳時，elapsed 會非常大，`refill` 直接補滿到 burst。
- 證據：`refilled_at` 以 epoch 秒存在 DB（`models/rate_bucket.py:18`），所以無法直接換成 monotonic clock。
- 修正：限制 elapsed：`min(max(0.0, now - refilled_at), rate_burst / rate_per_sec)`。

**L4. 逾時時 stdout/stderr tail 存成空字串，已產生的輸出遺失**（`service/executor#2`）
- 位置：`service/executor.py:79`、`:92`、`:95-106`
- 問題：`out=err=b""` 只在 `wait_for` 成功時才會被重新賦值。逾時分支用的是空 buffer，`_tail` 結果為 `''`。
- 證據：`:40-48` 的 tail buffer 是 coroutine 區域變數，task 被取消時一起丟掉。
- 修正：讓 buffer 在 timeout 後仍取得到（例如改成 task 加共享 buffer），kill 之後再讀 tail。

**L5. `async def run_task` 在 event loop 上做同步 DB commit**（`api.routes_runs#2`）
- 位置：`api/routes_runs.py:51-60`
- 問題：`:55` 的 `repo.add` 內部呼叫同步的 `session.commit()`（`repository/results.py:16`），會阻塞 executor 共用的 event loop，影響已在執行的 job 的 timeout 與輸出讀取。
- 證據：`service/executor.py:137` 在同一個 loop 上 `create_task`；`list_runs`（`:65`）則是同步 `def`，會被丟進 threadpool。
- 修正：DB 寫入改用 `run_in_threadpool`，或改寫成同步 def，再以 loop-safe 的方式 submit。

**L6. `list_for_task` 沒有 LIMIT，run 歷史會整批載入記憶體**（`repository/results.py#1`）
- 位置：`repository/results.py:25-29`
- 問題：沒有 `.limit()` 也沒有分頁，`api/routes_runs.py:68` 會把所有 row 全部轉成 RunOut。每次 POST /run 都新增一筆，數量沒有上限。
- 證據：對照 `repository/tasks.py:28-37` 加上 `routes_tasks.py:34` 有 `le=200` 的上限。注意 `tests/test_fr02.py:216-234` 依賴目前不分頁的行為。
- 修正：仿照 `list_page`，加入 keyset 分頁與 `limit` Query（`le=200`）。

## 3. 已駁回（14 筆）

- `service/auth.py#3`（T-01）：`auth.py:40-45` 對缺少或偽造的 key 一律回 401，而且所有 /v1 路由都經過這個 dependency。
- `service/auth.py#4`（T-02）：`repository/api_keys.py:23` 的 `revoked_at IS NULL` 已排除撤銷的 key。
- `service/auth.py#5`（T-03）：只存 SHA-256 雜湊，加上精確比對查詢，沒有可利用的時序分支（`auth.py:44`、`:28`）。
- `api/deps.py#1`（T-04）：scope 在 `auth.py:51` 檢查，早於資源查詢，403 不洩漏資源是否存在。
- `service/rate_limit.py#4`（原標高）：「429 路徑會占用 DB 連線」是 stateful limiter 的固有性質；BEGIN IMMEDIATE 是 `rate_buckets.py:14-18` 記載的設計選擇，不算 bug。
- `api/middleware.py#1`（T-06）：CORS 預設不安裝（`middleware.py:39-40`），`*` 會被 `config.py:46-47` 拒絕。
- `repository/tasks.py#1`（T-07）：參數全部 bind；`:37` 的 LIMIT 經過 `int()` 強制轉型。
- `repository/api_keys.py#1`（T-08）：只存 256-bit key 的 SHA-256，不存明文（`models/api_key.py:21`）。
- `migrations/versions/v3_split_results.py#1`（T-09）：round-trip 不會遺失資料（`:64`、`:70-74`），有測試覆蓋。
- `repository/session.py#4`（T-10）：`session.py:40-44` 在所有路徑都會 rollback/close，沒有連線外洩（殘餘缺口已列為 M5、L1）。
- `service/runner.py / executor.py#1`（T-11）：`shlex.split` 加 `create_subprocess_exec`（`executor.py:82-87`），沒有經過 shell。
- `api/error_handlers.py#1`（T-14）：500 回應固定為 `"internal server error"`（`errors.py:52`）。
- `service/redaction#1`（原標高，非 postgres 的 DB URL 未遮罩）：程式碼逐字照 SPEC.md:210 的 NFR-04 regex 實作，這是 spec 範圍的取捨，不是程式缺陷。
- `config.py#1`（T-16）：config 裡沒有 masked repr（宣告的緩解措施歸屬錯誤），但沒有任何路徑會 log 或回傳 DB URL，實際上沒有洩漏。

## 4. 修復優先序

1. **H1**：孤兒程序會累積並繞過 T-13 上限，可由 write scope 的使用者觸發。
2. **M1、M5**：DoS 與降級行為（排隊無上限；pool 耗盡時卡住後回 500）。
3. **M4、M3**：API 正確性（status filter 不能用；finished_at 數值錯誤）。M3 需要 migration。
4. **M2、M7**：輸出遭到破壞，以及無法追蹤 500。
5. **M6、L1**：config 驗證。兩者可以在 `config.py` 一起修，統一仿照 `port()`。
6. **L2–L6**：可以排進同一批處理。L6 要同步修改 `test_fr02.py:216-234`。

## 5. 方法

- 範圍：`03-development/src/` 下 45 個非測試檔案（`hunted_files` 有 sha256，targets 見 `.methodology/bug_hunt_targets.json`）。
- Lens：threat-model、correctness、concurrency、resilience、general。每筆 finding 都附 proving line、觸發條件與修正建議。
- 驗證：每筆 finding 都做反駁式驗證，產出 `verify_evidence` 或 `refute_evidence`。要「無可否認」才列為 confirmed；屬於設計取捨或 spec 範圍的，一律駁回。
- 合併：根因相同就合併成一項，保留各來源 ID，嚴重度取最高。
- 限制：部分項目的 confidence 為 low（M6、L1、L2、L3、L4、L5、L6），觸發條件需要 operator 設定或特定環境（時鐘跳動）；本報告未重新執行任何 runtime 驗證，「實測」敘述均引自 JSON。
