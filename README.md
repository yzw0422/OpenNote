# OpenNote

**OpenNote** 是一款面向个人知识管理的智能笔记与知识库应用。它把笔记、文档、知识图谱和 AI Agent 连接在一起，让用户不仅能保存资料，还能围绕自己的知识进行检索、追问、回顾与探索。

项目重点探索 **Knowledge Graph + Agentic RAG**：通过实体与关系组织分散的知识；由 Agent 按问题规划检索，结合本地资料和可选的联网搜索生成带来源依据的回答。

## 解决的问题

- **资料分散，难以找回**：统一管理笔记和 PDF、Word、PowerPoint、Markdown、TXT 等资料，并支持知识检索。
- **关键词检索难以理解语义**：使用向量与全文混合检索，并将相关实体、关系和原文片段纳入检索结果。
- **知识之间缺少联系**：从笔记和文档中抽取实体与关系，形成可视化知识图谱，并查看实体的来源。
- **AI 回答缺少个人上下文**：Agentic RAG 优先检索当前用户的笔记、文档和图谱证据；本地证据不足时，可按配置使用联网搜索补充。
- **学习资料难以持续复习**：通过每日回顾与 AI 复习题辅助知识巩固。

适用于个人学习与研究、项目资料整理、长期积累的主题知识库，以及需要从多份文档中查找关联信息的场景。

## 核心功能

- **笔记管理**：创建和编辑笔记、分类与标签、置顶、搜索、模板、批量操作及导出。
- **个人知识库**：上传 PDF、TXT、Markdown、DOCX、PPTX 文件；解析、分块并建立检索索引，支持文档详情和切片查看。
- **Agentic RAG 对话**：按问题规划检索步骤，执行本地混合检索或知识图谱检索，评估证据是否足以回答，并在需要时尝试联网搜索。
- **知识图谱**：从笔记和文档异步抽取实体、关系及来源关联；浏览图谱、搜索实体、查看邻居和来源，并支持实体与类型管理。
- **流式交互**：通过 SSE 展示 Agent 的检索阶段、工具调用和回答过程；图谱抽取也可推送事件。
- **Agent 工具**：通过对话搜索笔记、查看统计、获取关联推荐、管理回顾等；部分工具支持执行前人工确认。
- **学习回顾**：查看待回顾笔记、记录完成状态并生成 AI 复习题。
- **用户与会话**：JWT 登录认证、用户数据隔离、对话会话管理；支持中英文界面。

## 技术架构

```mermaid
flowchart LR
    U[用户] --> FE[Vue 3 + TypeScript 前端]
    FE -->|REST API / SSE| API[FastAPI 后端]
    API --> SQL[(MySQL<br/>用户、笔记、会话与任务)]
    API --> REDIS[(Redis<br/>缓存与会话支持)]
    API --> NEO[(Neo4j<br/>知识图谱、文档切片与向量/全文索引)]
    API --> LLM[OpenAI 兼容模型服务]
    API -. 可选 .-> WEB[联网搜索服务]
```

### Agentic RAG 流程

```text
用户问题
  → Agentic RAG 规划检索策略
  → 并行检索图谱证据与笔记/文档切片
  → 评估本地证据是否足以回答
  → 按需联网搜索并融合证据
  → Agent 结合上下文与工具生成流式回答
```

| 层次 | 主要技术 |
| --- | --- |
| 前端 | Vue 3、TypeScript、Vite、Pinia、Vue Router、Vue I18n、AntV G6、Tiptap |
| 后端 | Python 3.12+、FastAPI、Pydantic、SQLAlchemy Async、Uvicorn |
| Agent / RAG | LangChain、LangGraph、Agentic RAG、SSE、向量与全文混合检索 |
| 知识图谱 | Neo4j、Cypher、实体与关系抽取、异步图谱构建任务 |
| 数据与基础设施 | MySQL、Redis、Docker Compose |

> 向量索引和图谱使用 Neo4j；项目没有要求单独部署另一套向量数据库。联网搜索、视觉模型和重排序服务按配置启用。

## 快速开始

### 前置条件

- Python 3.12 或更高版本，并安装 [uv](https://docs.astral.sh/uv/)
- Node.js 22.18+（或 24.12+）及 npm
- Docker Desktop 或 Docker Engine + Compose（用于一键部署全套服务）
- OpenAI 兼容的聊天模型服务；建议同时配置嵌入模型以启用语义检索

### Docker 一键部署

首次部署时复制配置模板，并在两个 `.env` 文件中填写模型密钥和数据库强密码：

```powershell
Copy-Item .env.example .env
Copy-Item backend/.env.example backend/.env
```

两个 `.env` 都已被 Git 忽略，禁止提交到版本库。配置完成后在仓库根目录执行：

```powershell
.\start.ps1
```

脚本会构建并启动前端、后端、MySQL、Redis 和 Neo4j，所有资源统一归属于 `opennote` Compose 项目。也可以直接执行：

```powershell
docker compose up -d --build
```

启动完成后访问 `http://localhost:3000`，后端 API 文档位于 `http://localhost:8000/docs`。停止服务使用 `docker compose down`；数据保存在 Docker 命名卷中，普通的 `down` 不会删除数据。

### 本地开发

不使用 Docker 运行应用时，可以按以下步骤启动基础设施并分别运行前后端。

#### 1. 启动基础设施

在仓库根目录执行：

```bash
docker compose up -d mysql redis neo4j
```

首次运行会创建持久化数据卷。数据库密码从项目根目录的 `.env` 读取，所有示例值和占位符在使用前都应替换为随机强密码。

#### 2. 配置后端

在 `backend/.env` 中设置模型服务和基础设施连接信息。至少配置聊天模型 API 凭据，以及与本地 MySQL、Redis、Neo4j 相匹配的地址和凭据。常用变量如下：

```dotenv
SECRET_KEY=请设置随机生成的长密钥

OPENAI_BASE_URL=https://你的模型服务地址
OPENAI_API_KEY=你的模型服务密钥
OPENAI_MODEL_NAME=你的聊天模型名称

EMBED_BASE_URL=https://你的嵌入服务地址
EMBED_API_KEY=你的嵌入服务密钥
EMBED_MODEL_NAME=你的嵌入模型名称

MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=replace_with_the_same_password_configured_for_MySQL
MYSQL_DATABASE=chat_history

REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0

NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=replace_with_the_same_password_configured_for_Neo4j
```

根据部署情况，还可以设置 `CHAT_API_KEY`、`VISION_*`、`WEB_SEARCH_*` 和 `RERANKER_*`。模型服务地址、密钥及数据库密码请保存在本地环境变量或未提交的 `.env` 文件中，不要提交到版本控制。

安装依赖并启动 API：

```bash
cd backend
uv sync --frozen
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

启动后端时会初始化 MySQL 表、Redis 连接及后台资源。交互式 API 文档位于 `http://localhost:8000/docs`；健康检查为 `http://localhost:8000/health/live` 和 `http://localhost:8000/health/ready`。

#### 3. 启动前端

在另一个终端执行：

```bash
cd front/vue-flash
npm ci
npm run dev
```

打开 Vite 输出的本地地址（默认 `http://localhost:5173`）。开发服务器默认将 API 请求代理到 `http://localhost:8000`；如后端地址不同，可在前端 Vite 环境配置中设置 `VITE_PROXY_TARGET`。

生产构建：

```bash
cd front/vue-flash
npm run build
```

后端测试：

```bash
cd backend
uv run pytest
```

## 项目结构

```text
.
├── backend/
│   ├── app/
│   │   ├── agent/                 # LangChain / LangGraph Agent、工具与检查点
│   │   ├── graph/                 # 图谱抽取、服务、Neo4j 存储与后台任务
│   │   ├── rag/agentic_rag/       # RAG 规划、检索、证据评估与联网搜索
│   │   ├── router/                # FastAPI 路由
│   │   ├── services/              # 笔记、聊天、用户等业务服务
│   │   └── config/                # 应用配置
│   ├── tests/                     # 后端测试
│   ├── pyproject.toml
│   └── Dockerfile
├── front/
│   └── vue-flash/                 # Vue 3 + TypeScript 前端
├── docker-compose.yml             # MySQL、Redis、Neo4j 与应用服务定义
└── README.md
```

## 数据与运行说明

- 笔记、用户和会话等业务数据主要存储在 MySQL；Agent 检查点也使用 MySQL 持久化。
- 文档切片、向量/全文检索所需内容及知识图谱存储在 Neo4j；Redis 提供后端缓存/会话支持。
- 图谱抽取通过后台任务异步处理，上传或编辑内容后，图谱结果可能稍后更新。
- 本地检索默认限定当前用户的数据；启用联网搜索后，外部证据来自配置的搜索服务。
- 未配置或无法连接 Neo4j 时，知识图谱相关能力不可用；未配置联网搜索时，Agent 不会执行外部搜索。
- 上传能力支持 PDF、TXT、MD、DOCX、PPTX；视觉理解能力需额外配置相应模型服务。

## 开发与安全提示

- 请勿提交 `.env`、真实 API 密钥、生产数据库凭据或用户上传文件。
- 从 [`.env.example`](./.env.example) 和 [`backend/.env.example`](./backend/.env.example) 创建本地配置，不要直接修改模板填入真实密钥。
- 上线前还应根据实际环境收紧 CORS、网络访问、限流和文件存储策略。
- 安全问题请按照 [SECURITY.md](./SECURITY.md) 私下报告，不要先创建公开 Issue。
- 参与开发前请阅读 [CONTRIBUTING.md](./CONTRIBUTING.md)。

## 许可证

本项目采用仓库中的 [LICENSE](./LICENSE)。
