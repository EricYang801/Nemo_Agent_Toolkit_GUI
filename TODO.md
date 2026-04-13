## 2026-04-14 Final Hardening TODO (Completed)

- [x] 新增官方對齊範例：Direct Chat + System Prompt（保留原本 Groq 範例）
- [x] 對齊 NAT 官方 API payload：同時支援 /generate 與 /v1/chat/completions
- [x] 優化 server mode 效能：加入 server health 預檢短期快取，避免重複網路探測
- [x] 補齊回歸測試：chat payload/response parsing、server chat integration、health cache
- [x] 完成全量驗證：web typecheck、web tests、api tests 皆通過
- [x] 進行檔案冗餘檢查：新增檔案皆有實際引用或測試覆蓋，無多餘佔位檔

你現在是一位資深全端工程師、產品設計師、以及 AI tooling architect。請幫我從零建立一個可執行的 MVP 專案，目標是為 NVIDIA NeMo Agent Toolkit 製作一個「圖形化 workflow 編輯器 / low-code authoring UI」，盡量取代使用者直接手改 YAML 與部分樣板程式碼的流程。

請直接產出可執行程式碼、完整專案結構、必要文件、範例資料、以及啟動方式。不要只給我概念或偽代碼。若遇到合理但未明示的設計選擇，請自行做出工程上穩健的決策，並在 README 中說明。

==================================================
一、產品目標
==================================================

我要做的產品不是一般聊天 UI，而是一個「NeMo Agent Toolkit 的圖形化編輯器」。

核心目標：
1. 使用者可以用 GUI 建立、修改、驗證、預覽、執行 NeMo Agent Toolkit workflow。
2. GUI 必須能把編輯結果輸出成 YAML config。
3. GUI 也必須支援從既有 YAML 匯入並還原成可編輯畫面。
4. GUI 要能連接本地或遠端的 NeMo Agent Toolkit API server，做測試執行與結果展示。
5. 對於 built-in tools、LLM、workflow settings，要做到低程式碼編修。
6. 對於自訂 Python tool，不要求完全圖形化，但至少要能：
   - 建立 tool metadata
   - 產生 Python skeleton
   - 產生或更新必要的 package / plugin 樣板
   - 提醒使用者哪些部分必須手動補齊
7. 產品定位是「authoring + testing + export/import」，不是取代整個 NeMo runtime。

==================================================
二、技術前提與設計原則
==================================================

請以以下假設實作：
1. 前端：Next.js + TypeScript
2. UI：Tailwind CSS + shadcn/ui
3. workflow 畫布：React Flow
4. 狀態管理：Zustand
5. 表單與 schema 驗證：react-hook-form + zod
6. 後端：FastAPI（Python）
7. YAML 處理：ruamel.yaml 或 PyYAML，但要保留註解與格式時優先 ruamel.yaml
8. 後端負責：
   - YAML import/export
   - schema 驗證
   - 呼叫 nat CLI 或連接現有 nat API server
   - 管理專案檔案
   - 產生自訂 tool skeleton
9. 專案形式：monorepo
   - /apps/web
   - /apps/api
   - /examples
   - /docs
10. 請以本機開發優先，不要先做雲端帳號系統。
11. 優先做「local-first」MVP，資料可先存成專案資料夾中的 JSON + YAML。
12. 不要做過度工程化的微服務拆分。

==================================================
三、我要的 MVP 功能範圍
==================================================

A. Project / Workspace
1. 建立新專案
2. 開啟既有專案
3. 匯入既有 YAML config
4. 匯出 YAML config
5. 顯示最近開啟的專案

B. Workflow Visual Editor
1. 以節點圖方式呈現 workflow
2. 至少支援這幾類節點：
   - LLM
   - Tool / Function
   - Workflow root
   - Prompt / system instruction
   - Optional config block
3. 可新增、刪除、重新命名節點
4. 可編輯節點屬性
5. 能從視覺節點狀態生成 YAML
6. 能從 YAML 解析回節點圖
7. 右側屬性面板要可編輯：
   - 名稱
   - 類型
   - 描述
   - model / temperature / max tokens / timeout 等常見參數
   - tool_names
   - system prompt
   - 任意 key-value advanced settings

C. Component Library
1. 左側提供可拖拉的 palette
2. 內建一組預設元件：
   - simple llm config
   - simple tool config
   - simple workflow config
3. 元件分類：
   - Models
   - Tools
   - Workflow
   - Advanced / Custom
4. 先用本地 mock catalog 即可，不必一開始動態讀官方 registry
5. 但程式架構要預留未來由後端提供 catalog schema 的接口

D. YAML Preview / Source Mode
1. 畫面下方或分頁顯示 YAML 預覽
2. 支援雙向同步：
   - 視覺編輯 -> YAML 更新
   - YAML 編輯 -> 視覺圖更新
3. 若 YAML 內容超出 GUI 可理解範圍，不能直接崩潰
4. 對於無法完全可視化的區塊，要：
   - 保留原始 YAML
   - 明確標記為 advanced / raw block
   - 提示使用者此區塊只能在 source mode 編修

E. Validate / Lint
1. 一鍵驗證 config 結構
2. 顯示錯誤位置與欄位提示
3. 區分：
   - YAML syntax error
   - schema validation error
   - logical warnings（例如 workflow 引用了不存在的 tool）
4. 在 UI 上以 toast + inline error 方式顯示

F. Run / Test
1. 提供「Test Run」面板
2. 使用者可輸入 prompt / input
3. 支援兩種模式：
   - 直接呼叫後端，後端再呼叫 nat CLI
   - 呼叫既有 nat API server
4. 顯示執行結果
5. 顯示 intermediate logs（MVP 可先用 console-like panel）
6. 顯示 request / response payload
7. 允許設定：
   - API server base URL
   - workflow route / id
   - CLI mode or server mode

G. Custom Tool Skeleton Generator
1. 使用者可透過表單填寫：
   - tool name
   - description
   - input schema
   - output schema
   - module path
2. 按下產生後：
   - 建立 Python 檔
   - 建立最小可用函式 skeleton
   - 建立或更新必要 metadata
   - 產生 README 說明哪些內容需要手補
3. 這部分不用保證完全符合所有官方 plugin 細節，但結構要清楚、易改、可執行

H. Observability Hooks（MVP only）
1. 先不用整合完整第三方 observability 平台
2. 但要保留 hooks / abstraction
3. 至少在執行結果頁顯示：
   - 開始時間
   - 結束時間
   - duration
   - status
   - raw logs
4. 架構上預留未來接 Phoenix / LangSmith / Weave 的 adapter

==================================================
四、使用者體驗要求
==================================================

1. UI 必須專業、乾淨、適合工程師使用
2. 畫面建議切成：
   - 左側：component library
   - 中間：workflow canvas
   - 右側：properties inspector
   - 底部：tabs（YAML / Validation / Test Run / Logs）
3. 首頁要有：
   - New Project
   - Import YAML
   - Open Example
4. 提供至少 2 個範例專案：
   - 簡單 LLM + tool workflow
   - 含 custom advanced block 的 workflow
5. 所有操作都要有合理的空狀態與錯誤提示
6. 對於初學者，要有簡單 onboarding 提示
7. 但不要做成玩具感，要偏內部工具 / 開發者工具風格

==================================================
五、資料模型與工程要求
==================================================

請先定義清楚的資料模型，不要直接把 UI state 與 YAML 混在一起。

至少要有以下抽象：
1. Project
2. WorkflowDocument
3. GraphNode
4. GraphEdge
5. ComponentDefinition
6. ValidationIssue
7. RunRequest
8. RunResult
9. CustomToolTemplate

請實作：
1. 前端 domain types
2. 後端 pydantic models
3. 前後端 API contract
4. 型別一致性策略

若有必要，可以讓後端提供：
- /api/projects
- /api/workflows/import
- /api/workflows/export
- /api/workflows/validate
- /api/workflows/run
- /api/catalog/components
- /api/tools/generate

==================================================
六、非目標（這版先不要做）
==================================================

1. 不做多人協作
2. 不做登入系統
3. 不做正式 RBAC
4. 不做完整部署平台
5. 不做正式的雲端 database
6. 不做所有 NeMo component 類型的完整覆蓋
7. 不做完整 marketplace
8. 不做 production-grade auth
9. 不做完整 MCP / A2A 編輯器，只需預留擴充點
10. 不做過度花俏動畫

==================================================
七、實作品質要求
==================================================

請務必做到以下幾點：

1. 產出真實可執行的專案，不要只有片段。
2. 所有關鍵邏輯都要有註解。
3. README 要完整：
   - 安裝方式
   - 啟動方式
   - 專案結構
   - 主要設計決策
   - 已知限制
   - 未來擴充方向
4. 提供 .env.example
5. 提供至少一份 example YAML
6. 提供至少一份從 GUI 匯出的 YAML 範例
7. 加入基本測試：
   - 前端至少有 component / state / conversion 的基礎測試
   - 後端至少有 import/export/validate 的基礎測試
8. 加入 lint 與 format 設定
9. 加入 type-safe API 呼叫
10. 介面要能正常處理錯誤而不白屏

==================================================
八、YAML / Graph 轉換策略
==================================================

這一段很重要，請認真實作。

請設計一個「loss-minimizing」的轉換策略：

1. GUI 能理解的部分：
   - 轉成結構化 graph model
2. GUI 不能完全理解的部分：
   - 保存在 rawAdvancedBlocks
3. 匯出 YAML 時：
   - 結構化內容與 raw 區塊都要保留
4. 匯入 YAML 時：
   - 即使有陌生欄位，也不要直接丟掉
5. 請在 README 說明哪些欄位目前是 fully round-trippable，哪些只是 pass-through

==================================================
九、執行模式要求
==================================================

請支援兩種執行模式：

模式 A：CLI mode
- 後端接受 workflow config 與 input
- 在暫存資料夾寫出 YAML
- 呼叫 nat CLI 執行
- 收集 stdout / stderr
- 回傳結果給前端

模式 B：Server mode
- 後端代理呼叫既有的 NeMo Agent Toolkit API server
- 支援設定 base URL
- 支援基本 health check
- 將回應整理成 UI 可呈現格式

請將執行器做成可擴充 abstraction，不要把兩種模式寫死在 UI 裡。

==================================================
十、交付內容
==================================================

請直接輸出：
1. 完整專案檔案
2. 所有必要原始碼
3. README
4. 啟動說明
5. 範例資料
6. 測試檔
7. 若內容太長，請按檔案逐一輸出，使用清楚的檔名與路徑
8. 先從最小可用版本開始，但一定要能跑

==================================================
十一、你在實作時的工作順序
==================================================

請按照以下順序執行，不要跳來跳去：

Step 1. 規劃專案結構與資料模型
Step 2. 建立後端 API 與 YAML import/export/validate 核心
Step 3. 建立前端主畫面布局
Step 4. 建立 React Flow 畫布與節點編輯
Step 5. 實作 YAML preview 雙向同步
Step 6. 實作 Test Run 面板
Step 7. 實作 custom tool skeleton generator
Step 8. 補 README / examples / tests
Step 9. 做一次自我檢查，確認專案可跑

==================================================
十二、驗收標準
==================================================

只有同時滿足以下條件，才算完成：

1. 我可以啟動 web 與 api
2. 我可以從 GUI 建立一個簡單 workflow
3. 我可以看到對應 YAML
4. 我可以修改 YAML 並同步回 GUI
5. 我可以按 validate 並看到錯誤訊息
6. 我可以執行一次 test run
7. 我可以匯出 YAML
8. 我可以生成一個 custom tool skeleton
9. README 足以讓另一位工程師接手
10. 程式碼不是 demo 偽裝，而是真正能跑的 MVP

==================================================
十三、輸出格式
==================================================

請用以下格式輸出你的結果：

1. 先給我：
   - 高層架構說明
   - 專案樹狀結構
   - 關鍵設計決策

2. 再逐檔輸出完整程式碼：
   - 每個檔案都用明確標題標示路徑
   - 內容要完整，不要省略

3. 最後給我：
   - 啟動方式
   - 測試方式
   - 已知限制
   - 下一步建議

==================================================
十四、額外要求
==================================================

1. 優先穩定可跑，不要過度追求功能大全
2. 不要偷懶用大量 placeholder
3. 不要把關鍵邏輯留成 TODO
4. 但可以合理簡化非核心部分
5. 若你必須做任何假設，請明確寫在 README
6. 整體風格請像成熟 internal tool MVP，而不是 tutorial toy app

現在開始執行，直接產出完整專案。