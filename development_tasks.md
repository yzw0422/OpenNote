# RAG NoteBook 前后端开发任务文档

> 适用分支：`master`（当前智能笔记助手版本）  
> 目标：在现有 React + FastAPI 项目基础上，以可并行、可联调、可验收的方式完成前后端开发。

## 1. 项目基线

### 1.1 已有技术栈

| 层级 | 技术与现状 |
| --- | --- |
| 前端 | React 19、TypeScript、Vite、Tailwind CSS、Radix UI、Tiptap、React Router、Zustand、i18next、Axios、SSE |
| 后端 | FastAPI、Pydantic、SQLAlchemy 异步 ORM、MySQL、Redis、LangChain/Agent、Neo4j |
| AI/RAG | 文档解析与切片、向量/全文检索、Agentic RAG、重排序、联网搜索兜底、知识图谱抽取 |
| 鉴权 | JWT Bearer Token；用户数据按 `user_id` 隔离 |
| 运行端口 | 后端 `8000`，前端 Vite 默认 `3000`（以 `front/vite.config.ts` 为准） |

### 1.2 现有功能模块

- 用户注册、登录、退出、资料和密码管理
- Markdown/Tiptap 笔记的新建、编辑、删除、搜索、分类、标签、置顶、批量操作和导出
- 知识库文件上传、流式处理进度、文档详情、切片查看、图片访问、删除和清理
- Agentic RAG 流式问答、会话历史、会话删除、文档重排序
- 艾宾浩斯间隔重复回顾与 AI 复习题
- 笔记模板创建、编辑、删除和排序
- Neo4j 知识图谱总览、实体/关系/类型管理、邻居查询、关联来源和抽取事件 SSE

### 1.3 统一约定

1. 所有需要登录的接口必须携带 `Authorization: Bearer <jwt>`；前端收到 `401` 清理 token 并跳转 `/login`。
2. 普通接口返回 `ApiResponse`：`{ code, message, data }`；登录、注册、用户资料接口沿用后端现有的非统一包装格式，联调时以 OpenAPI 和实际响应为准。
3. 列表接口必须返回总数，分页字段使用 `page`、`page_size`；删除、批量操作必须支持幂等重试。
4. SSE 使用 `text/event-stream`，前端必须处理断线、取消请求和 `error/done/finish` 事件。
5. 所有用户可见文本必须进入 i18n；错误信息不得直接暴露堆栈、密钥、数据库连接串。
6. 分支从最新 `master` 创建；一个任务一个分支，一个 PR 只解决一个主题，禁止把前后端无关改动混在同一 PR。

## 2. 前后端职责边界

| 领域 | 后端职责 | 前端职责 |
| --- | --- | --- |
| 鉴权与安全 | JWT 签发/校验/黑名单、用户隔离、权限校验、限流、输入校验 | token 保存与注入、路由守卫、401 处理、登录态恢复、表单校验和安全展示 |
| 数据与业务规则 | ORM/Neo4j 数据模型、事务、分页、去重、复习算法、RAG 编排 | 调用 API、缓存页面状态、乐观更新、分页/筛选交互、错误和空状态 |
| AI/RAG | 文档解析、切片、向量化、重排序、Agent 工具、提示词、引用和 SSE 事件 | 流式文本/思考过程渲染、取消请求、引用跳转、上传进度和重试 |
| 知识图谱 | 实体/关系抽取、Neo4j 存储、图查询、合并和重抽取 | G6 画布、筛选/缩放/详情面板、实体编辑、来源跳转、事件提示 |
| 文件 | 类型/大小校验、落盘、MD5 去重、图片鉴权、清理孤儿数据 | 多文件选择、拖拽上传、进度展示、预览、下载和失败重试 |
| 可观测性 | 日志、健康检查、错误码、后台任务状态、审计信息 | toast/错误页、加载骨架、空状态、请求耗时体验，不吞掉关键错误 |

## 3. 后端开发任务

### BE-00 基线、配置与接口契约

- 分支：`feature/backend-foundation`
- 负责目录：`backend/main.py`、`app/core/`、`app/db/`、`app/schemas/`、`.env.example`、OpenAPI。
- 使用技术栈：Python 3.12、FastAPI、Pydantic v2、Starlette Middleware、`python-dotenv`、SQLAlchemy AsyncEngine/aiomysql、Redis asyncio client、Neo4j Python Driver、pytest/httpx。
- 实现方式：以 Settings/环境变量集中配置；使用 FastAPI dependency 注入数据库和当前用户；用 OpenAPI 自动生成接口契约；统一异常处理器和结构化日志中间件。
- 实现功能：
  1. 固化 MySQL、Redis、Neo4j、LLM、嵌入模型、重排序和联网搜索配置；敏感配置只从环境变量读取。
  2. 统一成功响应、异常响应、日志字段和请求追踪 ID；保留 `/health/live`、`/health/ready`。
  3. 补全 Pydantic 请求/响应模型、字段约束、分页上限、上传大小和允许扩展名。
  4. 确认 CORS、静态媒体目录、启动/关闭资源释放行为，并导出最新 `openapi.json`。
- 验收：空配置时服务能启动并明确提示缺失项；MySQL/Redis 不可用时 readiness 返回 503；`pytest` 基础测试通过。

### BE-01 用户认证与资料

- 分支：`feature/backend-auth`
- 负责目录：`app/router/user.py`、`app/utils/auth_utils.py`、`app/models/user_model.py`、相关 schemas/tests。
- 使用技术栈：FastAPI Security `HTTPBearer`、JWT（PyJWT 或现有 JWT 工具）、`passlib/bcrypt` 密码哈希、SQLAlchemy Async ORM、Redis token 黑名单/用户缓存、UploadFile、pytest。
- 实现方式：认证逻辑放在 dependency；用户唯一性使用数据库约束 + 事务校验；刷新/退出通过 Redis 黑名单控制 token 生命周期；头像以 UUID 文件名落盘并通过静态媒体或鉴权接口访问。
- 实现功能：注册（用户名/邮箱/电话唯一性）、登录（用户名或邮箱）、JWT 签发与刷新、退出黑名单、资料查询/更新、修改密码、头像上传。
- 接口范围：`/user/login/`、`/user/register/`、`/user/detail/`、`/user/update/`、`/user/reset-password/`、`/user/refresh-token/`、`/user/logout/`、`/file/upload/`。
- 验收：密码只存哈希；修改密码使旧 token 失效；跨用户访问返回 403/404；错误字段可被前端表单定位。

### BE-02 笔记核心与批量操作

- 分支：`feature/backend-notes`
- 负责目录：`app/router/note_router.py`、`app/services/note_service.py`、`app/models/note.py`、`app/schemas/models.py`。
- 使用技术栈：FastAPI APIRouter、Pydantic 请求模型、SQLAlchemy AsyncSession/事务、MySQL 索引与分页查询、Markdown/UTF-8 文件响应、pytest + httpx。
- 实现方式：路由只做参数和权限校验，业务集中在 Service；列表使用 `select/count/offset/limit`；批量操作使用单事务和 `IN (...)`；导出使用 `StreamingResponse` 或 `FileResponse`。
- 实现功能：笔记 CRUD、分页列表、标题/内容语义搜索、分类和标签筛选、统计、置顶、分类删除、批量删除/分类/置顶/下载、单篇 Markdown 导出。
- 接口范围：`/note/create`、`/note/{id}`、`/note/list`、`/note/search`、`/note/stats`、`/note/{id}/pin`、`/note/category/{category}`、`/note/batch/*`、`/note/{id}/download`。
- 业务要求：保存时更新时间递增；同一用户只能读写自己的笔记；批量接口部分 ID 不存在时返回明确结果；导出内容保留 Markdown 和 UTF-8 编码。
- 验收：分页、筛选、排序组合正确；删除后关联回顾记录和图谱抽取任务按约定处理；并发编辑不覆盖较新的更新时间（至少记录冲突策略）。

### BE-03 笔记 AI 能力与关联推荐

- 分支：`feature/backend-note-ai`
- 负责目录：`app/router/note_router.py`、`app/prompt/`、`app/rag/`、相关服务和测试。
- 使用技术栈：LangChain ChatModel（OpenAI 兼容协议）、PromptTemplate、Embedding 模型、Neo4j Vector/Full-text Search、RRF 融合、云端 rerank API、FastAPI `StreamingResponse`、asyncio、pytest mock。
- 实现方式：提示词模板版本化存放在 `app/prompt/`；AI 写作使用 SSE 增量事件；关联推荐并行检索笔记和知识库后统一重排；模型不可用时返回可识别的降级错误。
- 实现功能：自动标签/分类、联机补全、续写/扩写/摘要、当前笔记关联片段推荐；支持笔记库与知识库双源检索。
- 接口范围：`/note/{id}/auto-tag`、`/note/autocomplete`、`/note/assist/stream`、`/note/{id}/related`。
- 验收：流式接口可逐帧输出并在结束时发送终止事件；模型超时/失败返回可识别错误且不破坏原笔记；推荐结果带 `source`、相似度和预览。

### BE-04 知识库摄取、文档解析与图片

- 分支：`feature/backend-knowledge-base`
- 负责目录：`app/router/knowledge_router.py`、`app/router/knowledge_service.py`、`app/rag/document_handler/`、`app/rag/vector_store.py`、`app/rag/md5_manager/`、`app/utils/image_extractor.py`。
- 使用技术栈：FastAPI `UploadFile`/multipart、Python hashlib MD5、PyMuPDF 或现有 PDF loader、python-pptx、python-docx、文本切片器、Neo4j 向量索引、文件系统存储、SSE、Redis/后台任务、pytest。
- 实现方式：上传先做扩展名、MIME、大小和 MD5 校验；解析器按文件类型适配；切片结果写入向量库并记录元数据；多文件任务通过 async generator 推送 processing/completed/error/finish；图片路径使用 `resolve`/白名单防目录穿越。
- 实现功能：TXT/PDF/MD/PPTX/DOCX 上传；MD5 去重；文档解析、切片、向量化和入库；多文件 SSE 进度；文档/切片详情；PDF 图片鉴权访问；按文件名或 MD5 删除；用户知识库清理。
- 接口范围：`/knowledge/add/single`、`/knowledge/add/multiple`、`/knowledge/add/multiple/stream`、`/knowledge/list`、`/knowledge/detail`、`/knowledge/chunks`、`/knowledge/image/*`、`/knowledge/images/all/*`、`/knowledge/md5/*`、`/knowledge/delete/filename`、`/knowledge/clean`。
- 验收：重复文件不重复写入；单文件失败不影响同批其他文件；SSE 至少包含 processing/completed/error/finish；图片路径不能越权访问；清理操作只影响当前用户。

### BE-05 Agentic RAG 对话与会话

- 分支：`feature/backend-agentic-rag`
- 负责目录：`app/router/chat.py`、`app/router/chat_service.py`、`app/agent/`、`app/rag/agentic_rag/`、会话模型和服务。
- 使用技术栈：LangChain Agent/Tools、OpenAI-compatible ChatModel、async generator、SSE、Redis 会话缓存、SQLAlchemy MySQL 持久化、Neo4j 图检索、reranker、Tavily/联网搜索适配器、pytest-asyncio。
- 实现方式：RAG 管线与 Agent 回答解耦并行执行；通过 asyncio.Queue 转发 thinking 事件；回答帧携带引用元数据；客户端断开时取消任务；会话读写必须带 user_id 条件。
- 实现功能：查询规划、实体抽取、本地混合检索、图谱扩展、重排序、联网搜索兜底、证据融合、Agent 工具调用、带引用的流式回答；会话创建/读取/删除/按用户列表；文档重排序接口。
- 接口范围：`/chat/agent/query/stream`、`/chat/session/{id}`、`/chat/sessions`、`/chat/sessions/{user_id}`、`/chat/reorder`。
- SSE 约定：`thinking`（阶段和详情）、`response`（增量文本）、`done`（session_id 等）、`error`；RAG 失败时允许降级到无上下文 Agent，但必须记录日志。
- 验收：同一 session 的历史顺序正确；用户不能读取他人会话；限流生效；客户端断开后后台任务可取消；回答引用能追溯到笔记/知识库来源。

### BE-06 间隔重复回顾

- 分支：`feature/backend-review`
- 负责目录：`app/router/review_router.py`、`app/services/review_service.py`、`app/models/review_record.py`、回顾测试。
- 使用技术栈：FastAPI、SQLAlchemy Async ORM、Python `datetime/zoneinfo`、MySQL 事务/唯一索引、LangChain ChatModel（复习题生成）、pytest 参数化测试。
- 实现方式：将艾宾浩斯间隔计算封装为纯函数，服务层负责持久化；`done` 接口使用幂等更新；AI 题目输出通过 Pydantic 结构化校验，失败时使用固定兜底题型或明确错误。
- 实现功能：计算今日待回顾笔记、完成回顾并更新间隔/次数/时间、生成 AI 复习题（题目、选项、答案）。
- 接口范围：`/review/today`、`/review/done/{note_id}`、`/review/question/{note_id}`。
- 验收：重复提交完成操作幂等；时区统一使用服务端约定；没有可回顾内容返回空列表而非 500；题目生成失败不影响回顾打卡。

### BE-07 笔记模板

- 分支：`feature/backend-note-templates`
- 负责目录：`app/router/note_template_router.py`、`app/services/note_template_service.py`、`app/models/note_template.py`。
- 使用技术栈：FastAPI、Pydantic、SQLAlchemy Async ORM、MySQL `sort_order` 索引、事务批量更新、pytest/httpx。
- 实现方式：模板查询按 `is_default/user_id/sort_order` 排序；排序接口接收 ID 数组并在事务中重排；默认模板通过启动初始化或迁移脚本种子化。
- 实现功能：默认模板初始化、模板列表、新建、更新、删除、排序；模板字段包含名称、图标、分类、标题、内容、标签和排序值。
- 接口范围：`/note-template/list`、`/note-template/create`、`/note-template/{id}`、`/note-template/reorder`。
- 验收：默认模板不可被普通用户误删；排序保存后刷新仍保持；模板内容不能越权读取。

### BE-08 知识图谱与抽取事件

- 分支：`feature/backend-knowledge-graph`
- 负责目录：`app/graph/`、`app/models/graph.py`、`app/graph/routers/graph_router.py`、Neo4j worker 和测试。
- 使用技术栈：Neo4j Python Driver、Cypher、Neo4j 向量/全文索引、SQLAlchemy（抽取日志）、LangChain Structured Output、asyncio worker、FastAPI SSE、pytest。
- 实现方式：GraphStore 屏蔽 Cypher 细节；实体/关系操作使用事务和用户过滤；抽取任务由后台 worker 消费；Event Bus 向 `/api/graph/events` 推送进度；Neo4j 故障统一转换为 503。
- 实现功能：图谱总览、实体/类型/关系 CRUD、实体邻居和来源笔记、笔记/文档关联子图、搜索、实体合并、笔记重新抽取、抽取日志和 SSE 事件。
- 接口范围：`/api/graph/overview`、`/api/graph/entity/*`、`/api/graph/entities*`、`/api/graph/types*`、`/api/graph/relations*`、`/api/graph/search`、`/api/graph/notes/*`、`/api/graph/docs/*`、`/api/graph/events`、`/api/graph/extract-logs`。
- 验收：Neo4j 未配置/不可用时图谱接口返回 503 且不阻塞笔记、知识库、聊天主流程；所有查询按用户隔离；实体合并和重抽取具备事务/幂等保护。

### BE-09 质量、性能与发布

- 分支：`feature/backend-quality-release`
- 负责目录：`backend/tests/`、CI 配置、部署脚本、`docs/troubleshooting.md`。
- 使用技术栈：pytest、pytest-asyncio、httpx TestClient、覆盖率工具、ruff/black（如项目启用）、Docker/Compose、GitHub Actions、结构化 logging、Prometheus/OpenTelemetry（可选）。
- 实现方式：路由层、Service 层、数据隔离和 SSE 分层测试；CI 执行 lint、类型检查、单测和构建；通过超时、连接池、限流和日志脱敏控制生产风险。
- 实现功能：补齐路由/服务/权限/异常/SSE/数据隔离测试；为上传、聊天和图查询增加超时与限流；完善结构化日志、指标和备份/迁移说明。
- 验收：`pytest` 全量通过；关键接口有最小集成测试；启动、停止、数据库连接释放无资源泄漏；发布包不包含 `.env`、token、用户文件和调试日志。

## 4. 前端开发任务

### FE-00 应用壳、路由与设计系统

- 分支：`feature/frontend-foundation`
- 负责目录：`front/src/main.tsx`、`App.tsx`、`router/`、`layouts/`、`index.css`、公共组件和 API client。
- 使用技术栈：React 19、TypeScript、Vite、React Router DOM 6、Tailwind CSS、Radix UI、Lucide React、Zustand、Axios interceptors、React Error Boundary。
- 实现方式：路由使用 lazy/Suspense；鉴权由受保护布局和 Zustand store 共同处理；Axios 统一注入 JWT/处理 401；设计 token 使用 CSS variables + Tailwind；公共组件实现 loading/empty/error/confirm 状态。
- 实现功能：Main/Auth 布局、受保护路由、懒加载与加载骨架、侧边栏导航、响应式布局、主题切换、全局 toast、Axios token 注入、401 跳转、统一错误/空状态。
- 验收：未登录访问业务路由自动跳转登录；刷新页面登录态不丢失；桌面端和窄屏无横向溢出；公共组件具备键盘焦点和基础 aria 属性。

### FE-01 登录、注册、个人资料与设置

- 分支：`feature/frontend-auth`
- 负责页面：`pages/Login.tsx`、`Register.tsx`、`Profile.tsx`、`Settings.tsx`；API：`api/auth.ts`。
- 使用技术栈：React Hooks、TypeScript 类型、Axios、Zustand `useUserStore`、Radix Dialog/Select、原生表单校验或轻量 schema 校验、DOM `FormData`、i18next、Sonner。
- 实现方式：表单提交状态和字段错误独立管理；登录/注册成功写入 token 和用户信息；头像使用 multipart 上传；资料更新后替换新 token；密码输入提供强度和确认校验。
- 实现功能：登录/注册表单、密码确认、字段错误展示、退出、资料编辑、头像上传、密码修改、语言切换、主题切换。
- 验收：提交中禁用按钮并防重复提交；后端返回字段级错误可定位；修改资料/密码后使用新 token；头像加载失败有占位图。

### FE-02 笔记列表、编辑器与批量管理

- 分支：`feature/frontend-notes`
- 负责页面/组件：`pages/NoteList.tsx`、`NoteEditor.tsx`、`components/TiptapEditor.tsx`、`components/note/*`；API：`api/notes.ts`、`api/noteTemplates.ts`。
- 使用技术栈：React 19、Tiptap StarterKit/Link/Image/Table/TaskList、`marked`/Turndown、React Router 参数、Zustand、Axios、Tailwind、Radix Dialog、DOMPurify。
- 实现方式：编辑器以 Markdown/HTML 转换适配后端；列表筛选参数与 URL/query 状态同步；批量选择使用 Set；保存采用防抖 + AbortController；双链由 `WikiLink` 和 `wikiNav` 解析跳转。
- 实现功能：笔记分页/搜索/分类/标签筛选，置顶和批量操作；Tiptap Markdown 编辑、目录大纲、双链跳转、自动保存提示、导出/下载、删除确认；模板选择和模板管理入口。
- 验收：编辑器内容与服务端一致；离开页面前有未保存提示；批量操作显示成功/失败数量；双链命中笔记跳编辑器、命中实体跳图谱；危险操作需确认。

### FE-03 笔记 AI 辅助与关联片段

- 分支：`feature/frontend-note-ai`
- 负责组件：编辑器联机补全、AI 助手面板、`RelatedFragments`；API：`note/autocomplete`、`note/assist/stream`、`note/{id}/related`。
- 使用技术栈：React Hooks、AbortController、Fetch ReadableStream、SSE 自定义 `useSSE` hook、Tiptap Decoration/Plugin、Axios、Sonner、React Markdown。
- 实现方式：停顿计时器触发补全请求；幽灵文本使用 decoration 展示，Tab 采纳；AI 助手按事件增量渲染；组件卸载/笔记切换时 abort；关联片段按 source 分组并支持展开。
- 实现功能：停顿触发补全、Tab 采纳、续写/扩写/摘要、流式取消、关联笔记/知识库片段展开查看和来源标识。
- 验收：补全不会覆盖用户输入；流式失败可重试；切换笔记时取消旧请求；引用/片段展示相似度和完整内容。

### FE-04 知识库管理与文档查看

- 分支：`feature/frontend-knowledge-base`
- 负责页面/组件：`pages/KnowledgeBase.tsx`、`components/knowledge/DocumentDetailDrawer.tsx`；API：`api/knowledge.ts`。
- 使用技术栈：React、TypeScript、Fetch multipart、ReadableStream SSE、Axios、Radix Dialog/Popover、`AuthImage`、Tailwind、虚拟列表（可选 `react-window`）。
- 实现方式：拖拽区维护待上传队列；单个文件显示状态机（queued/uploading/processing/success/error）；SSE 事件按 filename 聚合进度；图片统一走带 JWT 的 blob 加载；详情抽屉分块加载。
- 实现功能：拖拽/多选上传、类型校验、并发队列、SSE 进度、文档列表、切片详情、PDF 图片预览、按文件名/MD5 删除、清空知识库、失败重试。
- 验收：处理进度按文件显示且不会因单文件失败卡死；删除前二次确认；图片请求自动带 JWT；大文档详情使用虚拟滚动或分段渲染。

### FE-05 AI 对话与会话历史

- 分支：`feature/frontend-chat`
- 负责页面：`pages/AIChat.tsx`、`Sessions.tsx`；API：`api/chat.ts`、`api/sessions.ts`。
- 使用技术栈：React、Fetch POST + `ReadableStream`、AbortController、Markdown 渲染（react-markdown + remark-gfm + rehype-highlight + DOMPurify）、Zustand 会话状态、Sonner、Tailwind。
- 实现方式：按 `thinking/response/done/error` reducer 更新消息；首帧显示规划状态；代码块和引用增量渲染；停止按钮 abort 请求；会话列表与详情 API 分离并支持刷新恢复。
- 实现功能：新建/切换/删除会话，问题输入，SSE 思考过程折叠、回答增量渲染、Markdown/代码高亮、引用来源、停止生成、断线重连提示。
- 验收：首帧 thinking 到达即可显示状态；`done` 后保存 session_id；刷新可恢复历史；停止生成不会留下半截 loading；发送按钮具备频率限制提示。

### FE-06 知识图谱可视化与实体管理

- 分支：`feature/frontend-knowledge-graph`
- 负责页面/组件：`pages/GraphPage.tsx`、`components/graph/GraphCanvas.tsx`、`EntityDetailPanel.tsx`；API：`api/graph.ts`。
- 使用技术栈：React、@antv/g6 5、D3 force（如现有布局使用）、TypeScript graph types、Axios、Fetch SSE、React Router `useSearchParams`、Radix Dialog、Tailwind。
- 实现方式：API GraphView 映射为 G6 nodes/edges；节点点击驱动详情面板和 URL 参数；筛选/邻居展开采用增量更新；实体编辑/合并成功后重新拉取局部图；图谱 503 进入降级空状态。
- 实现功能：G6 节点/边绘制、缩放/拖拽/筛选、实体搜索与 URL 参数选中、邻居展开、实体/类型编辑、合并/删除、来源笔记跳转、抽取 SSE 提示和重抽取。
- 验收：节点数量较大时仍可交互；图谱 503 显示降级提示而非白屏；编辑/合并后画布和详情同步刷新；来源链接只跳转用户有权限的内容。

### FE-07 回顾、模板、关于页与国际化

- 分支：`feature/frontend-review-settings`
- 负责页面：`DailyReview.tsx`、`Settings.tsx`、`AboutUs.tsx`；API：`api/review.ts`、`api/noteTemplates.ts`、i18n 资源。
- 使用技术栈：React、Axios、Zustand（主题/语言）、i18next + react-i18next、Radix Dialog/Select、拖拽排序（HTML5 Drag and Drop 或 @dnd-kit）、date-fns、Sonner。
- 实现方式：回顾页面按 today API 渲染卡片和题目弹窗；完成操作采用乐观移除并失败回滚；模板排序发送完整 ID 数组；所有文案集中在 `front/src/i18n/`。
- 实现功能：今日回顾列表、复习题弹窗、完成回顾、间隔信息；模板 CRUD/拖拽排序；中英文文案补齐、快捷键说明、版本和项目链接。
- 验收：回顾完成后列表即时更新；题目请求失败仍可完成回顾；所有导航、按钮、错误和空状态均有中英文文案。

### FE-08 前端质量与发布

- 分支：`feature/frontend-quality-release`
- 负责目录：`front/src/`、测试/CI、构建配置。
- 使用技术栈：TypeScript 6、Vite、ESLint、`tsc -b`、Vitest/React Testing Library（如补充测试）、MSW（API/SSE mock，可选）、npm CI、Docker/Nginx。
- 实现方式：从后端 OpenAPI 或手写契约生成/维护类型；CI 执行 lint、类型检查、单测和 `npm run build`；通过 `VITE_API_BASE_URL` 注入环境；生产构建启用 source map 策略和错误边界。
- 实现功能：API 类型与后端 OpenAPI 对齐、关键页面组件测试、SSE/上传 mock、ESLint/TypeScript 检查、构建产物和环境变量说明。
- 验收：`npm run lint`、`npm run build` 通过；生产环境 API 地址可配置；无硬编码 token、密钥和 localhost；关键交互有错误边界。

## 5. 功能—项目文件映射

以下映射以当前仓库目录为准。实现任务时优先修改“实现文件”，需要新增逻辑时放在同一模块目录，避免把业务代码堆到页面或路由入口中。

### 5.1 后端功能映射

| 任务 | 功能 | 实现文件 | 数据/配置/测试文件 |
| --- | --- | --- | --- |
| BE-00 | FastAPI 应用注册、CORS、启动/关闭 | `backend/main.py` | `backend/app/core/background_init.py`、`backend/app/core/settings.py`、`backend/tests/test_health.py` |
| BE-00 | 统一成功响应 | `backend/app/core/success_response.py` | `backend/tests/test_core_responses.py` |
| BE-00 | 异常转换、错误码与日志 | `backend/app/core/failed_response.py`、`backend/app/core/failed_response_register.py`、`backend/app/core/logger_handler.py` | `backend/tests/test_exception_register.py` |
| BE-00 | MySQL/Redis 连接和会话 | `backend/app/db/db_config.py`、`backend/app/db/redis_config.py`、`backend/app/services/database_session_manager.py` | `backend/tests/services/test_database_session_manager.py`、`backend/tests/test_redis_decorator.py` |
| BE-01 | 注册、登录、刷新 Token、退出 | `backend/app/router/user.py` | `backend/app/utils/auth_utils.py`、`backend/app/schemas/user_schemas.py`、`backend/tests/test_user_api.py`、`backend/tests/test_auth_utils.py` |
| BE-01 | 用户资料和密码修改 | `backend/app/router/user.py` | `backend/app/models/user_model.py`、`backend/tests/test_user_schemas.py` |
| BE-01 | 头像文件上传 | `backend/app/router/user.py`（`/file/upload/`） | `backend/app/utils/file_handler.py`、`backend/media/`、`backend/tests/test_file_api.py` |
| BE-02 | 笔记 CRUD、列表、分页筛选 | `backend/app/router/note_router.py` | `backend/app/services/note_service.py`、`backend/app/models/note.py`、`backend/app/schemas/models.py`、`backend/tests/test_note_api.py`、`backend/tests/services/test_note_service.py` |
| BE-02 | 笔记搜索、统计、分类删除 | `backend/app/router/note_router.py` | `backend/app/services/note_service.py`、`backend/tests/test_note_api.py` |
| BE-02 | 置顶和批量删除/分类/下载 | `backend/app/router/note_router.py` | `backend/app/schemas/models.py`、`backend/tests/test_note_api.py` |
| BE-02 | Markdown 导出与下载 | `backend/app/router/note_router.py` | `backend/app/utils/file_handler.py`、`backend/tests/test_file_handler.py` |
| BE-03 | 自动标签/分类 | `backend/app/router/note_router.py`、`backend/app/services/note_service.py` | `backend/app/prompt/auto_tag_prompt.txt`、`backend/tests/test_note_api.py` |
| BE-03 | 联机补全 | `backend/app/router/note_router.py`、`backend/app/services/note_service.py` | `backend/app/prompt/autocomplete_prompt.txt`、`backend/tests/test_note_api.py` |
| BE-03 | 续写/扩写/摘要 SSE | `backend/app/router/note_router.py`、`backend/app/services/note_service.py` | `backend/app/prompt/write_assistant_prompt.txt`、`backend/app/rag/sse_models.py`、`backend/tests/test_note_api.py` |
| BE-03 | 笔记与知识库关联推荐 | `backend/app/router/note_router.py`、`backend/app/services/note_service.py` | `backend/app/rag/vector_store.py`、`backend/app/rag/reorder_service.py`、`backend/tests/test_note_api.py` |
| BE-04 | 文件上传、扩展名和大小校验 | `backend/app/router/knowledge_router.py`、`backend/app/router/knowledge_service.py` | `backend/app/utils/file_handler.py`、`backend/app/config/document.yaml`、`backend/tests/test_knowledge_api.py` |
| BE-04 | TXT/PDF/MD/PPTX/DOCX 解析 | `backend/app/rag/document_handler/processor.py` | `backend/app/utils/pdf_multimodal_loader.py`、`backend/app/config/document.yaml`、`backend/tests/rag/test_document_processor.py`、`backend/tests/test_pdf_multimodal_loader.py` |
| BE-04 | 文本切片和向量写入 | `backend/app/rag/text_spliter.py`、`backend/app/rag/vector_store.py` | `backend/app/config/rag.yaml`、`backend/tests/rag/test_text_spliter.py`、`backend/tests/rag/test_vector_store.py` |
| BE-04 | MD5 去重记录 | `backend/app/rag/md5_manager/md5_store.py` | `backend/tests/rag/test_md5_store.py` |
| BE-04 | 多文件处理进度 SSE | `backend/app/router/knowledge_router.py`、`backend/app/router/knowledge_service.py` | `backend/app/rag/task_queue.py`、`backend/app/rag/sse_models.py`、`backend/tests/rag/test_task_queue.py` |
| BE-04 | PDF 图片提取和鉴权访问 | `backend/app/utils/image_extractor.py`、`backend/app/router/knowledge_router.py` | `backend/app/utils/path_tool.py`、`backend/tests/test_image_extractor.py` |
| BE-05 | Agent 工具和中间件 | `backend/app/agent/agent.py`、`backend/app/agent/agent_tools.py`、`backend/app/agent/agent_middleware.py` | `backend/tests/agent/test_agent.py`、`backend/tests/agent/test_agent_tools.py`、`backend/tests/agent/test_agent_middleware.py` |
| BE-05 | Agentic RAG 规划、检索、评估 | `backend/app/rag/agentic_rag/planner.py`、`local_retriever.py`、`evidence.py`、`evaluator.py`、`service.py` | `backend/app/config/rag.yaml`、`backend/app/prompt/agentic_rag_planner.txt`、`backend/tests/rag/test_agentic_rag_*.py` |
| BE-05 | 联网搜索兜底 | `backend/app/rag/agentic_rag/web_search.py` | `backend/app/config/rag.yaml`、`backend/tests/rag/test_agentic_rag_web_search.py` |
| BE-05 | 对话流式接口 | `backend/app/router/chat.py`、`backend/app/router/chat_service.py` | `backend/app/schemas/models.py`、`backend/tests/test_chat_api.py` |
| BE-05 | 会话持久化、查询、删除 | `backend/app/services/database_session_manager.py`、`backend/app/router/chat.py` | `backend/app/models/chat_history.py`、`backend/tests/test_chat_api.py` |
| BE-05 | 文档重排序 | `backend/app/router/chat_service.py`、`backend/app/rag/reorder_service.py` | `backend/tests/rag/test_reorder_service.py` |
| BE-06 | 今日待回顾和完成回顾 | `backend/app/router/review_router.py`、`backend/app/services/review_service.py` | `backend/app/models/review_record.py`、`backend/tests/test_review_api.py`、`backend/tests/services/test_review_service.py` |
| BE-06 | AI 复习题 | `backend/app/router/review_router.py`、`backend/app/services/review_service.py` | `backend/app/prompt/review_question_prompt.txt`、`backend/app/schemas/models.py` |
| BE-07 | 模板 CRUD 和排序 | `backend/app/router/note_template_router.py`、`backend/app/services/note_template_service.py` | `backend/app/models/note_template.py`、`backend/app/schemas/models.py`、`backend/tests/test_note_template_api.py`、`backend/tests/services/test_note_template_service.py` |
| BE-08 | 图谱 API（总览、搜索、邻居） | `backend/app/graph/routers/graph_router.py`、`backend/app/graph/services/graph_service.py` | `backend/app/graph/schemas/graph.py`、`backend/tests/graph/test_graph_api.py`、`backend/tests/graph/test_graph_service.py` |
| BE-08 | 实体/关系/类型 CRUD 与合并 | `backend/app/graph/storage/neo4j_graph_store.py` | `backend/app/graph/storage/neo4j_client.py`、`backend/app/models/graph.py`、`backend/tests/graph/test_neo4j_graph_store.py` |
| BE-08 | LLM 实体抽取和图谱构建 | `backend/app/graph/extraction/`、`backend/app/graph/services/graph_worker.py` | `backend/app/prompt/entity_extraction_prompt.txt`、`backend/tests/graph/test_entity_extractor.py`、`backend/tests/graph/test_graph_worker.py` |
| BE-08 | 抽取日志、重抽取、事件 SSE | `backend/app/graph/routers/graph_router.py`、`backend/app/graph/services/event_bus.py` | `backend/app/models/graph.py`、`backend/tests/graph/test_graph_events.py`、`backend/tests/graph/test_note_extraction_hook.py` |
| BE-09 | 路由/服务/权限/数据隔离测试 | 各模块 `backend/tests/test_*.py`、`backend/tests/graph/`、`backend/tests/rag/` | `backend/pyproject.toml`、`backend/requirements.txt`、CI 配置 |

### 5.2 前端功能映射

| 任务 | 功能 | 实现文件 | 类型/状态/测试文件 |
| --- | --- | --- | --- |
| FE-00 | 应用入口、布局和路由 | `front/src/main.tsx`、`front/src/App.tsx`、`front/src/router/index.tsx`、`front/src/layouts/MainLayout.tsx`、`front/src/layouts/AuthLayout.tsx` | `front/src/components/common/LoadingSkeleton.tsx`、`front/src/index.css` |
| FE-00 | Sidebar 导航和退出 | `front/src/components/layout/Sidebar.tsx` | `front/src/stores/useUserStore.ts`、`front/src/api/auth.ts` |
| FE-00 | Axios JWT 注入和 401 跳转 | `front/src/api/client.ts` | `front/src/api/endpoints.ts`、`front/src/stores/useUserStore.ts` |
| FE-00 | 主题/语言/全局状态 | `front/src/stores/useThemeStore.ts`、`useLanguageStore.ts`、`useSessionStore.ts` | `front/src/i18n/`、`front/src/index.css` |
| FE-01 | 登录和注册页面 | `front/src/pages/Login.tsx`、`front/src/pages/Register.tsx` | `front/src/api/auth.ts`、`front/src/types/api.ts`、`front/src/i18n/` |
| FE-01 | 个人资料、头像和密码 | `front/src/pages/Profile.tsx`、`front/src/pages/Settings.tsx` | `front/src/components/common/AuthImage.tsx`、`front/src/api/auth.ts` |
| FE-02 | 笔记列表、搜索、筛选、分页 | `front/src/pages/NoteList.tsx` | `front/src/api/notes.ts`、`front/src/types/api.ts`、`front/src/components/common/EmptyState.tsx` |
| FE-02 | 编辑器、Markdown、自动保存 | `front/src/pages/NoteEditor.tsx`、`front/src/components/TiptapEditor.tsx` | `front/src/api/notes.ts`、`front/src/components/note/OutlinePanel.tsx` |
| FE-02 | 标签、分类、批量操作 | `front/src/components/common/TagInput.tsx`、`TagBadge.tsx`、`front/src/components/note/BatchActionBar.tsx`、`CategoryManageDialog.tsx` | `front/src/api/notes.ts`、`front/src/types/api.ts` |
| FE-02 | 双链和来源跳转 | `front/src/components/WikiLink.tsx`、`front/src/utils/wikiNav.ts` | `front/src/api/graph.ts`、`front/src/api/notes.ts` |
| FE-03 | 联机补全 | `front/src/components/TiptapEditor.tsx`、相关 note hook | `front/src/api/notes.ts`、`front/src/types/api.ts` |
| FE-03 | AI 续写/扩写/摘要流式面板 | `front/src/pages/NoteEditor.tsx`、`front/src/components/TiptapEditor.tsx` | `front/src/hooks/useSSE.ts`、`front/src/api/notes.ts` |
| FE-03 | 关联片段推荐 | `front/src/components/note/RelatedFragments.tsx` | `front/src/api/notes.ts`、`front/src/types/api.ts` |
| FE-04 | 上传队列、拖拽和进度 | `front/src/pages/KnowledgeBase.tsx` | `front/src/api/knowledge.ts`、`front/src/types/api.ts`、`front/src/hooks/useSSE.ts` |
| FE-04 | 文档详情、切片和图片 | `front/src/components/knowledge/DocumentDetailDrawer.tsx`、`front/src/components/common/AuthImage.tsx` | `front/src/api/knowledge.ts`、`front/src/api/endpoints.ts` |
| FE-04 | 删除/清理和确认弹窗 | `front/src/pages/KnowledgeBase.tsx`、`front/src/components/common/ConfirmDialog.tsx` | `front/src/api/knowledge.ts` |
| FE-05 | 聊天输入、消息和 Markdown | `front/src/pages/AIChat.tsx` | `front/src/api/chat.ts`、`front/src/types/api.ts`、`front/src/index.css` |
| FE-05 | thinking/response/done/error SSE 渲染 | `front/src/pages/AIChat.tsx`、`front/src/hooks/useSSE.ts` | `front/src/api/chat.ts`、`front/src/types/api.ts` |
| FE-05 | 会话列表、详情和删除 | `front/src/pages/Sessions.tsx`、`front/src/stores/useSessionStore.ts` | `front/src/api/sessions.ts`、`front/src/api/endpoints.ts` |
| FE-06 | 图谱画布、布局、缩放和筛选 | `front/src/pages/GraphPage.tsx`、`front/src/components/graph/GraphCanvas.tsx` | `front/src/types/graph.ts`、`front/src/api/graph.ts` |
| FE-06 | 实体详情、编辑、合并和删除 | `front/src/components/graph/EntityDetailPanel.tsx` | `front/src/api/graph.ts`、`front/src/types/graph.ts` |
| FE-06 | 抽取事件 SSE 和重抽取 | `front/src/pages/GraphPage.tsx`、`front/src/hooks/useGraphEvents.ts` | `front/src/api/graph.ts`、`front/src/types/graph.ts` |
| FE-07 | 每日回顾和复习题 | `front/src/pages/DailyReview.tsx` | `front/src/api/review.ts`、`front/src/types/api.ts` |
| FE-07 | 模板选择与模板管理 | `front/src/pages/NoteEditor.tsx`、`front/src/pages/Settings.tsx` | `front/src/api/noteTemplates.ts`、`front/src/types/api.ts` |
| FE-07 | 中英文国际化 | `front/src/i18n/`、各 `front/src/pages/*.tsx` | `front/src/stores/useLanguageStore.ts` |
| FE-08 | API 类型和接口地址 | `front/src/types/api.ts`、`front/src/types/graph.ts`、`front/src/api/endpoints.ts` | 后端 `backend/openapi.json` |
| FE-08 | lint、类型检查和生产构建 | `front/package.json`、`front/tsconfig*.json`、`front/eslint.config.js`、`front/vite.config.ts` | CI 配置、`front/dist/`（构建产物） |

## 6. 联调顺序与交付流程

### 6.1 推荐合并顺序

1. `feature/backend-foundation` + `feature/frontend-foundation`
2. `backend-auth` + `frontend-auth`
3. `backend-notes` + `frontend-notes`
4. `backend-knowledge-base` + `frontend-knowledge-base`
5. `backend-agentic-rag` + `frontend-chat`
6. `backend-review`/`backend-note-templates` + `frontend-review-settings`
7. `backend-knowledge-graph` + `frontend-knowledge-graph`
8. 双方 `*-quality-release` 分支完成回归后合并 `master`

### 6.2 每个任务的提交要求

- 分支格式：`feature/<backend|frontend>-<模块>`；修复使用 `fix/<backend|frontend>-<模块>-<问题>`。
- 提交信息格式：`<type>(<scope>): <subject>`，例如 `feat(backend-notes): add paged note search`。
- PR 必须包含：变更说明、接口/页面截图（如适用）、测试命令及结果、配置变更、已知风险、关联任务编号。
- 后端 PR 必须附接口请求/响应示例或更新 OpenAPI；前端 PR 必须说明依赖的接口版本和异常态处理。
- 合并前由任务负责人完成自测，由另一端负责人完成联调确认；禁止直接向 `master` 推送。

### 6.3 联调环境变量与数据

- 后端：复制 `backend/.env.example` 为 `.env`，准备 MySQL、Redis、Neo4j（图谱任务需要）及 OpenAI 兼容模型配置。
- 前端：通过 Vite 环境变量配置后端地址；开发环境使用代理避免 CORS，生产环境使用同源或明确白名单。
- 联调数据：至少准备 1 个测试用户、1 篇 Markdown 笔记、1 个 PDF/TXT 文档、1 个模板、1 条回顾记录和一组图谱实体。
- 测试账号、token、真实 API Key 不得提交仓库；测试数据需可重复初始化和清理。

## 7. Definition of Done（完成定义）

一个任务只有同时满足以下条件才能合并：

1. 功能与本文件任务范围一致，未把业务规则转移给另一端猜测实现。
2. 接口字段、HTTP 状态码、SSE 事件和错误结构已记录并与另一端验证。
3. 正常态、加载态、空态、错误态、无权限态和取消/重试态均已处理。
4. 后端有对应单元/集成测试，前端至少完成类型检查、构建和关键交互自测。
5. 完成用户数据隔离、安全检查、日志脱敏和资源释放检查。
6. PR 描述、分支命名、提交信息、截图/日志和回滚方案完整。

## 8. 云筏集 Vue 3 前端重构方案

### 8.1 当前结构评估

云筏集目录 `C:/Users/yzwer/Desktop/云筏集/云筏集/vue-flash` 当前是 Vite + Vue 3 初始工程，结构本身不乱，但还处于骨架阶段：

- `src/views/` 只有 `PlaceholderView.vue`，现有业务路由全部指向占位页。
- `src/views/layout/layoutaside.vue` 同时承担导航数据、图标资源、退出登录和样式，后续菜单变多后会变成高耦合文件。
- `src/utils/request.ts` 已有 Axios 封装，但 API 按业务域尚未拆分，响应码兼容和登录态恢复也应集中处理。
- `src/types/index.ts` 只有通用分页类型，笔记、知识库、会话、图谱等领域类型应拆分或按领域扩展。
- 尚未建立 `api/`、`stores/`、`components/common/`、`components/business/` 等业务边界。

建议保留现有 `assets/` 和 `views/layout/` 兼容入口，新增按业务域的目录；不要把所有接口、状态和页面逻辑集中到一个组件中。

### 8.2 Vue 3 推荐目录

```text
vue-flash/src/
├── api/                         # 按领域封装 HTTP/SSE 请求
│   ├── client.ts                # Axios 实例、JWT、401/错误处理
│   ├── endpoints.ts             # 接口地址常量
│   ├── auth.ts                  # 用户认证
│   ├── notes.ts                 # 笔记和模板
│   ├── knowledge.ts             # 知识库上传/文档
│   ├── chat.ts                  # Agent 对话/SSE
│   ├── sessions.ts              # 会话历史
│   ├── review.ts                # 间隔重复
│   └── graph.ts                 # 知识图谱
├── components/
│   ├── common/                  # Button、Dialog、EmptyState、Loading
│   ├── layout/                  # Sidebar、Header、Breadcrumb
│   ├── notes/                   # 编辑器、标签、批量操作
│   ├── knowledge/               # 上传队列、文档抽屉、切片卡片
│   ├── chat/                    # 消息气泡、引用、思考过程
│   └── graph/                   # G6 画布、实体面板
├── composables/                 # useSSE、usePagination、useUpload
├── layouts/                     # MainLayout、AuthLayout
├── router/                      # 路由和鉴权守卫
├── stores/                      # Pinia：auth、session、settings
├── types/                       # api.ts、graph.ts、common.ts
├── views/
│   ├── auth/                    # Login/Register
│   ├── dashboard/               # 首页概览
│   ├── notes/                   # 列表/编辑器
│   ├── chat/                    # AI 对话/会话
│   ├── knowledge/               # 知识库
│   ├── review/                  # 每日回顾
│   ├── graph/                   # 知识图谱
│   └── system/                  # 个人信息/设置/关于
├── config/                      # 导航、运行时配置
└── styles/                      # 主题变量、全局样式
```

### 8.3 Vue 3 任务与文件位置

| 任务 | 分支 | 主要文件 | 技术栈 |
| --- | --- | --- | --- |
| VF-00 工程基线和路由守卫 | `feature/frontend-vue-foundation` | `src/main.ts`、`src/router/index.ts`、`src/layouts/`、`src/stores/auth.ts` | Vue 3 Composition API、`<script setup>`、Vue Router 5、Pinia、TypeScript、Vite |
| VF-01 请求层和接口契约 | `feature/frontend-vue-api` | `src/api/client.ts`、`src/api/endpoints.ts`、`src/types/` | Axios、Axios Interceptor、JWT Bearer、Pydantic/OpenAPI 对齐、TypeScript |
| VF-02 登录和用户中心 | `feature/frontend-vue-auth` | `src/views/auth/LoginView.vue`、`src/views/system/ProfileView.vue`、`src/stores/auth.ts` | Vue Form、Pinia、Axios、`FormData`、路由 meta 鉴权 |
| VF-03 笔记模块 | `feature/frontend-vue-notes` | `src/views/notes/`、`src/components/notes/`、`src/api/notes.ts` | Vue 3、Tiptap Vue、Markdown 转换、Pinia/局部状态、AbortController |
| VF-04 知识库模块 | `feature/frontend-vue-knowledge` | `src/views/knowledge/`、`src/components/knowledge/`、`src/api/knowledge.ts` | multipart、Fetch ReadableStream/SSE、拖拽上传、文件状态机 |
| VF-05 AI 对话和会话 | `feature/frontend-vue-chat` | `src/views/chat/`、`src/components/chat/`、`src/composables/useSSE.ts` | Fetch SSE、ReadableStream、AbortController、Markdown 渲染、Pinia |
| VF-06 图谱模块 | `feature/frontend-vue-graph` | `src/views/graph/`、`src/components/graph/`、`src/api/graph.ts` | @antv/g6、Cypher 返回模型映射、Vue 响应式、SSE |
| VF-07 回顾、模板和设置 | `feature/frontend-vue-system` | `src/views/review/`、`src/views/system/`、`src/api/review.ts` | Vue 3、Pinia、date-fns、拖拽排序、i18n |
| VF-08 质量与发布 | `feature/frontend-vue-quality` | `package.json`、`eslint.config.ts`、`tsconfig.app.json`、CI | vue-tsc、ESLint、Oxlint、Prettier、Vitest/Playwright（可选）、Vite build |

### 8.4 模块边界规则

1. `views` 负责页面编排，不能直接写复杂 Axios 请求；请求放入 `api`，跨页面状态放入 Pinia。
2. `components` 只负责可复用 UI 和交互，通过 props/emits 或 composable 通信；不直接修改其他模块的 store。
3. `api` 只处理请求、响应转换和错误归一化，不包含页面跳转和 toast 文案。
4. `composables` 复用异步流程（SSE、上传、分页、自动保存），必须在卸载时取消请求或关闭连接。
5. `types` 与后端接口字段保持一致；后端接口变更必须同时更新 `endpoints.ts`、领域类型和联调记录。
6. `views/layout/layoutaside.vue` 后续只作为兼容入口，新的导航数据迁移到 `src/config/navigation.ts`，新的侧边栏放到 `src/components/layout/`。
