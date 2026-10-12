# 后端接口文档

本文档根据 `backend/app/main.py` 实际挂载的 FastAPI 路由及其请求/响应代码整理。接口路径均相对于服务根路径；具体主机和端口由运行配置决定。文件上传接口使用 `multipart/form-data`，普通请求和 JSON 响应使用 UTF-8。

## 通用约定

### 认证

除注册、登录、根级健康检查和问候接口外，接口通过 `Authorization: Bearer <token>` 传递登录接口返回的 JWT。未提供或无效的 token 通常返回 HTTP 401。部分受保护接口仍以请求体/查询参数为准，用户身份由 token 获取，不需要客户端传 `user_id`。

### JSON 响应

大多数业务接口使用以下信封：

```json
{
  "code": 200,
  "message": "操作结果",
  "data": {}
}
```

`data` 可以是对象、数组或 `null`；只返回消息的接口通常省略 `data` 或返回 `null`。用户认证接口和根级 `/health`、`/hello/{name}` 使用各自的响应结构，不使用上述信封。

### 流式响应

SSE 接口的响应类型为 `text/event-stream`，每条消息以 `data: ...\n\n` 发送。聊天流的 `data` 是 JSON；笔记写作辅助流发送文本片段；知识库上传和图谱事件发送 JSON 进度事件。下载接口返回二进制文件，不是 JSON。

## 健康检查

| 方法与路径 | 请求参数 | 返回数据 |
|---|---|---|
| `GET /health/live` | 无；无需认证 | JSON 信封，`data.status` 为 `ok`。|
| `GET /health/ready` | 无；无需认证 | MySQL、Redis 可连接时返回 `data.status: "ok"`；检查失败返回 HTTP 503。|
| `GET /health` | 无；无需认证 | `{"message":"The service is healthy"}`。此路径在应用入口中重复声明，响应相同。|
| `GET /hello/{name}` | 路径：`name`，字符串 | `{"message":"Hello {name}"}`。|

## 用户与认证

| 方法与路径 | 请求参数 | 返回数据 |
|---|---|---|
| `POST /user/register` | JSON：`username` 字符串、`email` 邮箱、`password` 字符串（6–20 字符）、`confirm_password` 字符串（6–20 字符）、`telephone` 字符串（可选） | `{"status":200,"message":"注册成功","user":User,"token":"JWT"}`。|
| `POST /user/login` | JSON：`username` 或 `email`（字段均可选）、`password` 字符串（6–20 字符） | `{"message":"登录成功","user":User,"token":"JWT"}`。|
| `GET /user/detail` | Bearer token | 直接返回 `User` 对象，不带响应信封；用户不存在时为 `null`。|
| `POST /user/reset_password` | JSON：`old_password`、`new_password`、`confirm_password`（均为 6–20 字符）；Bearer token | `{"message":"密码重置成功","token":"当前 token"}`。|
| `POST /user/refresh_token` | JSON：`token` 字符串；Bearer token | `{"message":"刷新token成功","token":"新 JWT","expire_time":过期时间戳}`。|
| `POST /user/update` | JSON：`username`、`telephone`、`avatar`、`gender`、`bio`，均可选；Bearer token | `{"message":"更新成功","user":User,"token":"新 JWT"}`。|
| `POST /user/logout` | Bearer token | `{"message":"退出成功"}`。|

`User` 对象字段：`uuid`、`user_id`、`id`（字符串或 null）、`username`、`email`、`telephone`、`gender`、`bio`、`avatar`、`status`、`date_joined`、`last_login`、`is_active`。其中资料字段可为 null，时间字段为 ISO 日期时间字符串或 null。注册/登录/更新接口的服务层构造 `UserResponse`，因此成功响应中的这些字段都存在（可选字段为 null）；`/user/detail` 从缓存/数据库返回相同字段集合。

## 文件上传

| 方法与路径 | 请求参数 | 返回数据 |
|---|---|---|
| `POST /file/upload` | `multipart/form-data`：文件字段 `file`；Bearer token | 成功：`{"success":true,"data":{"url":"media/images/<随机短 ID>.<原扩展名>","alt":"当前加载较为缓慢，请稍后重试","href":"与 url 相同"}}`。服务端同时将 `url` 写入当前用户的 `avatar`。上传失败返回 HTTP 500 `{"detail":"文件上传失败"}`；用户不存在返回 HTTP 404 `{"detail":"用户不存在"}`。|

## 聊天与 Agent

| 方法与路径 | 请求参数 | 返回数据 |
|---|---|---|
| `POST /chat/agent/query/stream` | JSON：`query` 必填字符串；`session_id` 可选字符串。无 session ID 时服务端创建新会话。 | SSE 的 `data` 为 JSON。常见帧：`{"type":"response","content":"","session_id":"..."}`（初始化）；`{"type":"thinking","stage":"...","content":"...","details":{...}}`；回答分片 `{"type":"response","content":"文本分片"}`；审批中断 `{"type":"interrupt","run_id":"...","payload":{"action_request":...},"session_id":"..."}`；错误 `{"type":"error","content":"...","session_id":"..."}`；结束 `{"type":"done","session_id":"..."}`。RAG 思考阶段及 `details` 见本表后说明。当前路由转发 RAG 事件时使用 `json.dumps({event})`，其中 event 是字典，会导致不可哈希错误；收到 RAG 思考事件时流可能在初始帧后异常中断。|
| `POST /chat/agent/resume` | JSON：`session_id` 字符串、`decisions` 字典数组（默认空数组，用于审批决定） | 与上方相同的 SSE 帧；不存在待恢复任务时依次发送 `{"type":"error","content":"RESUME_MISMATCH"}` 和 `{"type":"done"}`。|
| `GET /chat/session/{session_id}` | 路径：`session_id`；Bearer token | JSON 信封；`data` 为 `{"session_id":"...","pending_run_id":"...或null","history":[["用户消息","助手消息"],...]}`。|
| `GET /chat/session/{session_id}/pending` | 路径：`session_id`；Bearer token | JSON 信封；`data` 为 `{"run_id":"...","payload":{"action_request":...},"query":"原始问题"}`；无待处理任务或无法读取中断时为 null。|
| `GET /chat/session/{session_id}/approval` | 路径：`session_id`；Bearer token | JSON 信封；`data` 为 `{"run_id":"...","payload":{"action_request":...},"query":"原始问题","checkpoint_id":"...","active":true}`。`active` 表示是否仍待审批；找不到审批快照时为 null。|
| `GET /chatsessions` | 无；代码未声明认证依赖 | JSON 信封；`data` 为 `{"sessions":["session_id",...]}`。|
| `GET /chat/sessions/{user_id}` | 路径：`user_id`；Bearer token | 预期 JSON 信封；`data.sessions` 为会话 ID 数组。但路由调用了 `handle_get_user_sessions`，当前 `ChatService` 中实际定义的方法名为 `handle_get_user_session`，因此现状会触发服务端错误，不能保证返回该结构。|

RAG `thinking.details` 按阶段变化：`agentic_plan` 含 `query/source/steps/need_retrieval/allow_web_fallback/step_count/reason`；`local_retriever` 含 `status`，检索完成时另含 `queries/evidence_count/results`；`answerability` 含 `answerability/confidence/reason/web_queries`；`web_search` 含 `status`，检索完成时另含 `queries/evidence_count/results`；`evidence_fusion` 含 `local_count/web_count/fused_count`；`context_ready` 含 `context_chars/evidence_count`。结果预览对象字段为 `id/source/title/score/url/preview`。工具事件阶段 `tool_start/tool_end` 的 details 含 `tool`，并分别可含 `tool_input` 或 `tool_output`。

## 知识库

上传接口使用 `multipart/form-data`；单文件字段名为 `file`，多文件字段名为 `files`。上传支持格式以接口代码/服务校验为准：单文件及普通多文件接口说明支持 TXT、PDF；流式多文件接口说明支持 TXT、PDF、MD、PPTX、DOCX。

| 方法与路径 | 请求参数 | 返回数据 |
|---|---|---|
| `POST /knowledgeadd/single` | 表单文件：`file`；Bearer token | JSON 信封，消息说明上传文件并写入向量库成功。**当前实际注册路径缺少斜杠**；源码路径写作 `add/single`。|
| `POST /knowledge/add/multiple` | 表单文件数组：`files`；Bearer token | JSON 信封，消息包含处理文件名。|
| `POST /knowledge/add/multiple/stream` | 表单文件数组：`files`；Bearer token | SSE `event: progress`，`data` JSON 字段为 `event_type/message/total_files/file_index/filename/step/progress/failed_count/slice_success_count/success_count/error_message/chunk_count` 的子集（空值字段省略）。`event_type`：`start`、`error`、`slicing_completed`、`writing`、`completed`、`finish`。`start` 含总文件数；`error` 可含 `step`、错误描述及文件信息；切片完成含 `chunk_count`；`finish` 含成功/失败数且 `progress=100`。|
| `DELETE /knowledge/clean` | 无；Bearer token | JSON 信封：`{"code":200,"message":"已成功删除用户上传的所有向量","data":null}`。|
| `POST /knowledge/md5/clear` | 查询参数：`delete_documents` 布尔值，默认 `true`；Bearer token | JSON 信封；`data:null`。消息区分同时删除文档或保留文档。|
| `POST /knowledge/md5/delete/{md5_value}` | 路径：`md5_value`；查询参数：`delete_documents` 布尔值，默认 `true`；Bearer token | 成功时 JSON 信封、`data:null`，消息说明是否一并删除文档；记录不存在返回 HTTP 404 `{"detail":"MD5记录 ... 不存在"}`。|
| `GET /knowledge/md5/list` | 无；Bearer token | JSON 信封；`data={"records":[MD5Record,...],"total_count":整数}`。`MD5Record` 字段：`filename`（字符串或 null）、`md5`（字符串）、`original_filename`（字符串或 null）、`upload_time`（字符串或 null）。|
| `GET /knowledge/delete/filename` | 查询参数：`filename` 字符串、`delete_documents` 布尔值（默认 `true`）；Bearer token | 成功时 JSON 信封、`data:null`，消息说明删除范围；文件不存在返回 HTTP 404 `{"detail":"文件 ... 不存在"}`。|
| `GET /knowledge/md5/{md5_value}` | 路径：`md5_value`；Bearer token | JSON 信封；`data` 为 `MD5Record`：`filename/md5/original_filename/upload_time`；记录不存在返回 HTTP 404。|
| `GET /knowledge/list` | 无；Bearer token | JSON 信封；`data={"documents":[KnowledgeDocument,...],"total_count":整数}`。文档字段：`id`、`filename`、`original_filename`、`user_id`、`chunk_count`、`preview`、`created_at`；`preview` 最长 100 字符（超长追加 `...`）。|
| `GET /knowledge/detail` | 查询参数：`filename` 字符串；Bearer token | 实际 JSON 信封的 `data` 字段为 `id/filename/user_id/chunk_count/context/images/md5/created_at/chunks`；每个 chunk 为 `chunk_id/index/content_type/page/images`。注意：实际服务返回 `context`、`md5`、`content_type`，与 Pydantic 声明的 `content`、无 `md5`、`content` 不一致；本路由返回 `JSONResponse` 信封，不会按 response_model 自动过滤。|
| `GET /knowledge/chunks` | 查询参数：`filename` 字符串；Bearer token | 实际 `data={"filename":"...","total_chunks":整数,"chunks":[...]}`。每个 chunk：`chunk_id/index/content/metadata/images`；`metadata={"md5":"...","page":整数或null,"user_id":"..."}`。注意总数字段实际为 `total_chunks`，不是响应模型中的 `total_count`。|
| `GET /knowledge/image/{md5}/{filename}` | 路径：`md5`、`filename`；Bearer token | 图片二进制响应，根据扩展名返回图片 Content-Type；图片不存在返回 HTTP 404。|
| `GET /knowledge/images/all/{md5}` | 路径：`md5`；Bearer token | JSON 信封；`data={"md5":"...","images":{"文件名":"data:image/png;base64,..."}}`。`images` 的键为图片文件名，值为带 MIME 前缀的 Base64 Data URL；目录不存在时为空对象。|

## 笔记

笔记对象字段：`id`、`user_id`、`title`、`content`、`tags`、`category`、`is_pinned`、`created_at`、`updated_at`。除特别说明外，以下接口均要求 Bearer token。

| 方法与路径 | 请求参数 | 返回数据 |
|---|---|---|
| `POST /note/create` | JSON：`title`、`content` 必填；`category` 字符串可选；`tags` 字符串数组可选 | JSON 信封；`data` 为 `NoteResponse`：`id/user_id/title/content/tags/category/is_pinned/created_at/updated_at`。时间字段为字符串或 null，`tags/category` 可为 null。|
| `GET /notelist` | 查询参数：`page`（默认 1，最小 1）、`page_size`（默认 10，1–100）、`category`、`tags`、`sort_by`（`updated_at`/`created_at`/`title`，默认 `updated_at`） | 预期 `data={"notes":[NoteResponse,...],"total":整数}`；每个笔记字段同上。**当前实际注册路径缺少斜杠**；源码路径写作 `list`。另：服务函数返回 SQLAlchemy `count_stmt` 而非已查询的总数，导致 `data.total` 不是整数且可能在 JSON 编码时触发 HTTP 500。|
| `GET /note/search` | 查询参数：`q` 必填搜索词 | JSON 信封；`data={"notes":[NoteResponse,...],"total_count":整数}`；每个笔记字段同上。检索失败/无结果时 `notes=[]`、`total_count=0`。|
| `POST /note/batch/delete` | JSON：`ids` 字符串数组 | JSON 信封：`{"code":200,"message":"笔记批量删除成功","data":null}`。|
| `POST /note/batch/download` | JSON：`ids` 字符串数组 | ZIP 文件下载，内含 Markdown 文件；响应头含 `Content-Disposition`。|
| `PUT /note/batch/category` | JSON：`ids` 字符串数组、`category` 字符串 | JSON 信封，`data:null`；`message` 为成功信息并附带实际更新条数。|
| `PUT /note/batch/pin` | JSON：`ids` 字符串数组、`is_pinned` 布尔值 | JSON 信封，`data:null`；`message` 为成功信息并附带实际更新条数。|
| `GET /note/stats` | 无 | 当前实现返回 `data={"total":总笔记数,"categories":整数,"uncategorized":整数}`；源码把 `categories` 设为未分类数量，且 `categories` 与 `uncategorized` 值相同。预期分类数组虽已查询但没有放入返回对象，这是实现缺陷。|
| `DELETE /note/category/{category}` | 路径：`category` | JSON 信封；`data={"deleted_count":实际删除数}`。|
| `POST /note/autocomplete` | JSON：`context` 字符串 | JSON 信封；`data={"completion":"补全文本","success":true或false}`。空上下文或模型异常时返回空字符串和 `false`。|
| `POST /note/assist/stream` | JSON：`content` 字符串、`action` 字符串（默认 `continue`；提示注释列出 `continue`、`expend`、`summarize`） | SSE 原始文本，无 JSON 包装：每个模型文本片段一条 `data: <文本>\n\n`，正常结束为 `data: done\n\n`；异常时发送 `data: [ERROR:str<异常>]]\n\n`。|
| `PUT /note/{note_id}` | 路径：`note_id`；JSON 可选字段：`title`、`content`、`category`、`tags`、`is_pinned` | 成功时 `data` 为提交的 `NoteUpdate` 对象，包含以上全部键，未提交字段为 null；不是持久化后的完整笔记。笔记不存在时 `data:null`。|
| `PUT /note/{note_id}/pin` | 路径：`note_id` | JSON 信封；成功时 `data` 为完整 `NoteResponse`；不存在时 `data:null`。|
| `DELETE /note/{note_id}` | 路径：`note_id` | JSON 信封，`data:null`；`message` 分别表示删除成功或笔记不存在。|
| `GET /note/{note_id}` | 路径：`note_id` | JSON 信封；成功时 `data` 为完整 `NoteResponse`；不存在时 `data:null`。|
| `POST /note/{note_id}/auto-tag` | 路径：`note_id` | JSON 信封，`data:null`；消息说明触发了后台标签生成，或笔记不存在。|
| `GET /note/{note_id}/related` | 路径：`note_id` | JSON 信封；`data` 为最多 3 项的数组，每项为 `{"id":"来源 ID","title":"标题","content_preview":"最多150字符的预览","content":"命中的完整切片文本","similarity":浮点数,"source":"note或knowledge_base"}`；无笔记/无检索结果时为空数组。|
| `GET /note/{note_id}/export` | 路径：`note_id` | JSON 信封；成功时 `data={"markdown":"带 frontmatter 的 Markdown","filename":"<note_id>.md"}`；找不到笔记时 `data:null`。Markdown 包含 YAML 风格的 title/tags/category/created_at/updated_at 元数据及正文。|
| `POST /note/{note_id}/download` | 路径：`note_id` | Markdown 文件下载，响应类型 `text/markdown`；响应头含 `Content-Disposition`。|

## 笔记模板

| 方法与路径 | 请求参数 | 返回数据 |
|---|---|---|
| `GET /note_template/list` | 无；Bearer token | JSON 信封；`data` 为模板数组。每项：`id/user_id/name/icon/category/title/content/tags/is_default/sort_order/created_at/updated_at`；`tags` 为空数组或字符串数组，时间为字符串或 null。首次调用且没有模板时先创建 6 个默认模板。|
| `POST /note_template/create` | JSON：`name` 必填；`icon`（默认 `FileText`）、`category`、`title`、`content`、`tags`（默认空数组）可选 | JSON 信封；`data` 为完整模板对象，字段同上；新建模板 `is_default=false`，`sort_order` 为当前最大排序值加一。|
| `PUT /note_template/reorder` | JSON：`ids` 模板 ID 字符串数组 | JSON 信封，`data:null`；`message` 表示排序成功或失败。|
| `PUT /note_template/{template_id}` | 路径：`template_id`；JSON 可选字段：`name`、`icon`、`category`、`title`、`content`、`tags` | JSON 信封；成功时 `data` 为完整模板对象；不存在时 `data:null`。当前服务允许更新内置模板。|
| `DELETE /note_template/{template_id}` | 路径：`template_id` | JSON 信封，`data:null`；自定义模板删除成功；不存在或内置模板不可删除时返回对应消息。|

## 回顾

| 方法与路径 | 请求参数 | 返回数据 |
|---|---|---|
| `GET /review/today` | 无；Bearer token | JSON 信封；`data={"reviews":[Review,...],"total_count":整数}`。每项字段：`review_id/note_id/title/content_preview/tags/category/review_count/last_review_at/interval_days`；`content_preview` 最长 200 字符，标签/分类可为 null，回顾时间可为空。|
| `POST /review/done/{note_id}` | 路径：`note_id`；Bearer token | 成功：`data={"success":true,"message":"回顾记录已更新","review_count":整数,"interval_days":整数,"next_review_at":"YYYY-MM-DD HH:MM:SS"}`。记录不存在：`data:null`，顶层 `message` 为失败原因。|
| `GET /review/question/{note_id}` | 路径：`note_id`；Bearer token | JSON 信封；`data={"question":"题目","choices":["选项",...],"answer":"答案"}`。笔记不存在时 question 为“笔记不存在”、choices 为空数组、answer 为空字符串；模型异常时返回预设问题及四个默认选项。|

## 知识图谱

图谱服务不可用时，部分接口返回 HTTP 503。实体对象：`{"id":字符串,"user_id":字符串,"name":字符串,"display_name":字符串,"type_id":字符串或null,"description":字符串或null,"aliases":字符串数组,"confidence":浮点数,"source_note_ids":字符串数组}`。类型对象：`id/user_id/name/display_name/color/icon/is_system`。图谱视图为 `{"nodes":[{"id":"...","label":"...","node_type":"entity|note|doc","entity_type_id":"...或null"}],"edges":[{"id":"...","source":"...","target":"...","kind":"relation|wiki","relation_type":"...或null"}]}`。

| 方法与路径 | 请求参数 | 返回数据 |
|---|---|---|
| `GET /api/graph/overview` | 查询参数：`types` 逗号分隔类型 ID（可选）、`limit`（1–100，可选）；Bearer token | JSON 信封；`data` 为上方完整结构的图谱视图。|
| `GET /api/graph/entity/{entity_id}` | 路径：`entity_id` | JSON 信封；`data` 为实体对象；不存在时返回消息。|
| `POST /api/graph/entity/{entity_id}/neighbors` | 路径：`entity_id`；查询参数：`depth`（默认 1，范围 1–3） | JSON 信封；`data` 为上方完整结构的邻居图谱视图。|
| `POST /api/graph/entity/{entity_id}/sources` | 路径：`entity_id` | JSON 信封；`data` 为来源关联数组，每项：`{"entity_id":"实体ID","note_id":"来源标题","source_type":"note或doc","source_name":"标题或文件名","mention_count":整数,"context":[{}...]}`。`context` 从 Neo4j 的 `context_json` 解析为字典数组，字典内部键随抽取数据变化；当前服务把来源标题放进 `note_id`，文档来源也如此。|
| `POST /api/graph/entity/{doc_id}/related` | 路径：`doc_id` | JSON 信封；`data` 为上方完整结构的文档关联图谱视图。|
| `GET /api/graphsearch` | 查询参数：`q` 必填，至少 1 个字符；Bearer token | JSON 信封；`data.entities`（`id`、`name`、`type`）和 `data.notes`（`id`、`title`）。**当前实际注册路径缺少斜杠**；源码路径写作 `search`。|
| `GET /api/graph/extract-logs` | 查询参数：`note_id` 可选 | JSON 信封；`data` 为最近最多 50 条日志数组，每项字段：`note_id/source_type/content_hash/status/new_count/update_count/error_message`。|
| `POST /api/graph/entities` | JSON：`name`、`display_name` 必填；`type_id`、`description` 可选；`aliases`、`source_note_ids` 字符串数组（默认空数组）；`confidence` 数值（默认 0） | JSON 信封；`data` 为创建或更新后的实体。|
| `GET /api/graph/entities/{entity_id}` | 路径：`entity_id`；JSON 请求体：同实体字段（`EntityIn`） | JSON 信封；`data` 为更新后的完整实体对象；实体不存在时 `data:null`。**注意：当前实现以 GET 方法接收更新请求体。**|
| `DELETE /api/graph/entities/{entity_id}` | 路径：`entity_id` | JSON 信封；删除成功消息。|
| `POST /api/graph/entities/merge` | JSON：`target_id`、`source_id` 字符串 | JSON 信封；`data` 为合并后的完整实体对象；相同 ID 时返回该目标实体（若不存在则为 null）。|
| `GET /api/graph/types` | 无 | JSON 信封；`data` 为实体类型数组，字段包括 `id`、`user_id`、`name`、`display_name`、`color`、`icon`、`is_system`。|
| `POST /api/graph/types` | JSON：`name`、`display_name` 必填；`color` 默认 `#000000`；`icon` 可选 | JSON 信封；`data` 为创建或更新后的类型。|
| `PUT /api/graph/types/{type_id}` | 路径：`type_id`；JSON：同实体类型创建字段 | JSON 信封；`data` 为 upsert 后的类型。|
| `DELETE /api/graph/types/{type_id}` | 路径：`type_id` | JSON 信封；删除成功消息。|
| `POST /api/graph/relations` | JSON：`source_id`、`target_id`、`relation_type` 必填；`properties` 对象（默认空对象）；`confidence` 数值（默认 0） | JSON 信封；`data` 为关系对象：`{"id":"...","user_id":"...","source_id":"...","target_id":"...","relation_type":"...","properties":{},"confidence":0.0}`。|
| `DELETE /api/graph/relations/{relation_id}` | 路径：`relation_id` | JSON 信封；删除成功消息。|
| `POST /api/graph/notes/{note_id}/re-extract` | 路径：`note_id` | JSON 信封；`data.triggered` 布尔值，表示是否触发重新抽取。|
| `GET /api/graph/events` | 无；Bearer token；保持 SSE 长连接 | SSE `data` JSON 事件：成功为 `{"type":"extract_done","note_id":"...","source_type":"note或doc","status":"success","new_count":整数,"update_count":整数}`；失败为 `{"type":"extract_failed","note_id":"...","source_type":"note或doc","status":"failed","error":"错误摘要"}`；15 秒无事件时为 `{"type":"ping"}`。|

## 校验与错误

请求体或参数校验失败通常返回 HTTP 422，响应结构为 `{"detail":[{"loc":[...],"msg":"...","type":"..."},...]}`；普通 HTTP 异常一般为 `{"detail":"错误描述"}`。认证失败返回 HTTP 401，业务资源不存在时可能返回 HTTP 404；知识图谱服务不可用时返回 HTTP 503。限流由中间件和部分路由依赖共同控制，触发时的状态码/响应体取决于限流实现。

> 路由中存在若干路径字符串未以 `/` 开头的声明（知识库单文件上传、笔记列表、聊天会话列表、图谱搜索）。文档按 FastAPI 路由前缀与源码路径拼接后的当前路径记录；建议后续统一修正这些路径声明并同步更新文档。