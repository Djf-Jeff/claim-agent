# ClaimLens

ClaimLens 是一个面向任务三“多源信息核验助手”的可运行 Demo。用户输入一段待核验文本后，系统会抽取关键断言、生成检索式、组织证据、评估证据立场与质量，并生成带引用的核验报告。

## Features

- 断言级核验：把长文本拆成可验证的原子断言。
- 多源证据组织：展示来源、发布时间、摘要和引用链接。
- 证据分栏组织：支持证据、反驳/限制证据、信息不足证据分开展示。
- 证据冲突概览：用分布条展示支持、反驳、部分支持和证据不足的比例。
- 证据立场判断：支持、反驳、部分支持、证据不足。
- 可信度评分：综合来源质量、相关性、时效性和冲突情况。
- Agent 轨迹展示：通过 SSE 实时展示从输入理解到报告生成的执行过程。
- 用户反馈：支持记录“有帮助/不准确”反馈，为后续策略优化留出接口。
- 多种输入：支持直接输入文本、粘贴网页 URL、导入本地文本文件。
- 三种检索模式：
  - 稳定演示：只使用内置 AI/科研相关证据库。
  - 联网检索：使用 Brave Search、DuckDuckGo HTML、OpenAlex、Semantic Scholar、arXiv、Wikipedia 等公开来源。
  - 混合模式：内置证据库 + 联网来源，兼顾稳定性和真实性。

## Project Structure

```text
ClaimLens/
  backend/        FastAPI 核验流水线
  frontend/       React + Vite 工作台界面
  docs/           演示脚本和设计说明
  examples/       示例输入
  docker-compose.yml
```

## Run Locally

### Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Optional Qwen enhancement:

```bash
# backend/.env
QWEN_BASE_URL=https://your-qwen-compatible-endpoint/v1
QWEN_API_KEY=your-api-key
QWEN_MODEL=qwen-plus
BRAVE_SEARCH_API_KEY=your-brave-search-key
```

When configured, Qwen is used for claim extraction and evidence stance classification. If the API is unavailable, the backend falls back to deterministic rules.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`.

## Docker

```bash
docker compose up --build
```

Frontend: `http://127.0.0.1:5173`  
Backend: `http://127.0.0.1:8000/api/health`

## API

```http
POST /api/verify
Content-Type: application/json

{
  "text": "Transformer 最早由 Google 提出，并且已经完全取代 RNN。",
  "retrieval_mode": "hybrid",
  "source_url": "https://example.com/article"
}
```

For real-time progress, use `POST /api/verify/stream`, which returns Server-Sent Events with `step` and `result` events.

## Demo Notes

推荐录屏展示，脚本见 `docs/demo-script.md`。设计说明见 `docs/design-notes.md`。

## Backend Modules

The backend verification flow is split into small modules:

- `claim_extractor.py`: claim extraction and claim type classification.
- `query_planner.py`: multi-query generation for each claim.
- `document_fetcher.py`: best-effort webpage fetching and evidence passage extraction.
- `evidence_ranker.py`: relevance scoring, core-entity filtering, and evidence ordering.
- `online_retrieval.py`: online retrieval orchestration.
- `web_search.py`: keyless general web search fallback, isolated for future Brave/Bing/Tavily replacement.
- `brave_search.py`: Brave Search API integration.
- `feedback_store.py`: local JSONL feedback logging.
- `file_extractor.py`: uploaded text file extraction.
- `evidence_builder.py`: source retrieval, relevance filtering, and evidence object construction.
- `stance_classifier.py`: layered support/refute/partial/insufficient stance classification.
- `scoring.py`: verdict and confidence scoring.
- `report_generator.py`: citation-style Markdown report generation.
- `qwen_client.py`: optional OpenAI-compatible Qwen client with rule-based fallback.
