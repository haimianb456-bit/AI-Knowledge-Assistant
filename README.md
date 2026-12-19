# DevKnowledge AI — AI Knowledge Assistant

**基于 RAG 的个人技术知识库与智能问答系统**

DevKnowledge AI 是一个基于大语言模型和 RAG（Retrieval-Augmented Generation，检索增强生成）技术构建的 AI 知识库应用。

用户可以上传 Markdown 技术文档，构建个人知识库，并通过自然语言与 AI 进行交互。系统根据用户问题检索知识库中的相关内容，将检索结果作为上下文交给大语言模型生成回答，同时提供参考来源，帮助用户更准确地理解和查询技术资料。

项目采用前后端分离架构，结合本地 Embedding 模型与 Chroma 向量数据库，实现从文档处理、向量化、语义检索到 AI 回答生成的完整 RAG 流程。

---

## 一、项目预览

> 此处可以放置项目首页、知识库管理页面、AI 对话页面和来源引用效果截图。

建议截图展示：
- AI 智能对话界面
- 知识库文档管理界面
- RAG 检索回答及来源引用
- SSE 流式回答效果

---

## 二、核心功能

### 1. AI 智能对话

- 接入 Groq 大语言模型服务。
- 支持自然语言问答。
- 支持流式响应，逐步展示模型生成内容。
- 支持对话历史保存与查看。

### 2. RAG 知识库问答

- 支持 Markdown 技术文档上传。
- 自动提取文档文本并进行分块处理。
- 使用本地 Embedding 模型生成文本向量。
- 将向量数据存储在 Chroma 向量数据库中。
- 根据用户问题进行语义检索。
- 将检索结果作为上下文传递给大语言模型。

### 3. 知识库来源引用

- 展示回答所依据的知识库文档。
- 提供检索片段及来源信息。
- 尽量保证回答内容与知识库原文对应。
- 当知识库检索不到相关资料时，按照系统规则进行提示，避免将无关知识库内容作为回答依据。

### 4. 知识库管理

- 支持知识库 Markdown 文档上传。
- 展示文档信息及文本片段数量。
- 支持知识库文档管理。
- 支持按照知识库检索范围进行问答。

### 5. 对话历史管理

- 使用 SQLite 保存会话及消息记录。
- 支持历史对话查询。
- 保存 AI 回答及其关联的来源信息。

---

## 三、产品设计与项目作品集

本项目围绕软件研发人员在技术文档查询过程中的实际需求展开产品设计，重点关注知识库管理、AI 技术问答和回答来源可追溯三个核心环节。

### 1. 产品定位

面向软件研发人员的 AI 技术知识库问答助手，帮助用户集中管理技术文档，并通过自然语言快速查询 API 文档、开发规范和技术说明。

### 2. 核心用户痛点

- 技术文档分散，查找 API 参数和开发规范耗时。
- 长文档信息较多，手动定位目标内容效率较低。
- 通用大模型回答缺少项目内部资料依据，结果不易核实。

### 3. 产品设计重点

- **知识库管理：** 支持技术文档上传、解析、分类和管理。
- **RAG 技术问答：** 基于知识库检索结果组织回答。
- **来源引用：** 展示回答所依据的文档和文本片段，方便用户核对。
- **知识库外拒答：** 缺少有效知识依据时，按照系统规则进行拒答。

### 4. 产品需求文档

- [PRD 产品需求文档（PDF）](docs/DevKnowledge_AI_PRD.pdf)
- [PRD 产品需求文档（Word）](docs/DevKnowledge_AI_PRD.docx)

> 注：PRD 包含现有功能说明及后续规划，具体实现状态以项目代码和实际运行情况为准。

## 四、技术栈

| 技术 | 应用场景 |
|---|---|
| Vue 3 | 前端页面开发 |
| JavaScript | 前端业务逻辑 |
| Axios | 前后端接口通信 |
| MarkdownIt | Markdown 内容解析与渲染 |
| DOMPurify | HTML 内容安全处理 |
| FastAPI | Python 后端服务 |
| Groq API | 大语言模型调用 |
| FastEmbed | 本地文本向量化 |
| Chroma | 向量数据存储与检索 |
| SQLite | 会话及消息数据持久化 |
| Python | RAG 业务逻辑与后端开发 |

---

## 五、系统架构

```text
                 用户
                  |
                  v
          Vue 3 前端应用
                  |
          Axios / SSE 请求
                  |
                  v
             FastAPI
                  |
        +---------+---------+
        |         |         |
        v         v         v
     对话管理   知识库管理   RAG 检索
        |         |         |
        v         v         v
      SQLite   文档处理   Chroma
                  |         ^
                  v         |
              文本切分      |
                  |         |
                  v         |
              FastEmbed ----+
                  |
                  v
             检索相关片段
                  |
                  v
             Groq API
                  |
                  v
             AI 回答生成
                  |
                  v
          来源引用与流式输出
                  |
                  v
              Vue 3 展示
```

---

## 六、RAG 工作流程

1. **文档上传**：用户上传 Markdown 技术文档。
2. **文本处理**：后端提取文档内容，并按照 Markdown 标题和段落等结构进行文本切分。
3. **文本向量化**：使用 FastEmbed 加载本地 Embedding 模型，将文本片段转换为向量。
4. **向量存储**：将文本片段及其向量保存到 Chroma。
5. **语义检索**：用户提出问题后，将问题转换为向量，在知识库中检索相关片段。
6. **上下文构建**：将检索结果及来源信息组织成模型上下文。
7. **模型生成**：调用 Groq 大语言模型，根据用户问题和检索内容生成回答。
8. **结果展示**：前端展示回答、Markdown 内容以及对应的参考来源。

---

## 七、项目目录

```text
vue-fastapi-groq-rag/
│
├── backend/
│   ├── app/
│   │   ├── config.py          # 应用配置
│   │   ├── database.py        # SQLite 数据库操作
│   │   ├── llm.py              # 大模型调用与输出处理
│   │   ├── main.py             # FastAPI 接口入口
│   │   ├── rag.py              # RAG 检索与文档处理
│   │   └── schemas.py          # 请求数据模型
│   │
│   ├── data/                   # 本地数据库及向量数据
│   ├── .env                    # 本地环境配置
│   └── requirements.txt        # Python 依赖
│
├── frontend/
│   ├── src/
│   │   ├── api/
│   │   │   └── chat.js         # 对话接口
│   │   ├── App.vue             # 主页面
│   │   └── style.css           # 页面样式
│   │
│   └── package.json
│
├── user-api-docs.md            # 示例知识库文档
├── .gitignore
└── README.md
```

---

## 八、本地运行

### 1. 环境要求

- Python 3.10+
- Node.js 18+
- npm
- 可用的 Groq API Key

### 2. 克隆项目

```bash
git clone https://github.com/haimianb456-bit/AI-Knowledge-Assistant.git

cd AI-Knowledge-Assistant
```

### 3. 启动后端

进入后端目录：

```bash
cd backend
```

创建 Python 虚拟环境：

```bash
python -m venv .venv
```

激活虚拟环境（Windows CMD）：

```cmd
.venv\Scripts\activate
```

安装依赖：

```bash
pip install -r requirements.txt
```

配置环境变量：

在 `backend` 目录下创建 `.env` 文件：

```env
LLM_API_KEY=你的_GROQ_API_KEY
LLM_BASE_URL=https://api.groq.com/openai/v1
LLM_MODEL=openai/gpt-oss-120b

DATABASE_PATH=data/chat.db
CHROMA_PATH=data/chroma

RAG_TOP_K=4
RAG_CHUNK_SIZE=800
RAG_CHUNK_OVERLAP=120
```

请根据实际项目配置调整模型名称和其他参数。

启动后端：

```bash
uvicorn app.main:app --reload
```

默认访问地址：

```text
http://127.0.0.1:8000
```

API 文档：

```text
http://127.0.0.1:8000/docs
```

### 4. 启动前端

重新打开一个终端，进入前端目录：

```bash
cd frontend
```

安装依赖：

```bash
npm install
```

启动开发服务器：

```bash
npm run dev
```

根据终端输出的地址访问前端应用。

---

## 九、项目实践与技术重点

本项目重点实践了以下技术内容：

- 前后端分离架构及接口联调。
- 基于 FastAPI 的后端接口开发。
- 大语言模型 API 集成。
- Embedding 模型本地部署与调用。
- Chroma 向量数据库的使用。
- RAG 文档切分、向量存储与语义检索。
- 检索上下文构建与来源引用。
- SSE 流式响应处理。
- SQLite 数据持久化。
- Markdown 内容解析与安全渲染。

---

## 十、后续规划

- 扩展 PDF、DOCX 等文档格式支持。
- 完善知识库分类与文档管理能力。
- 优化检索效果及召回质量。
- 探索混合检索与 Rerank 重排序。
- 增强多轮对话中的上下文管理。
- 探索基于 LangGraph 的 Agent 工作流。

以上为后续规划，不代表这些功能已经全部实现。

---

## 十一、项目说明

本项目是一个持续迭代的个人 AI 应用开发实践项目，主要用于探索大语言模型应用开发、RAG 知识库问答及前后端工程化实践。

欢迎交流与提出建议。

**技术方向：AI Application Development / RAG / LLM Application**
