import React from "react";
import ReactDOM from "react-dom/client";
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardCheck,
  FileText,
  Link,
  Loader2,
  Radar,
  Search,
  ShieldCheck,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  Upload,
} from "lucide-react";
import "./styles.css";

type Verdict =
  | "verified"
  | "mostly_supported"
  | "partially_supported"
  | "insufficient"
  | "likely_false";

type Stance = "support" | "refute" | "partial" | "insufficient";
type RetrievalMode = "demo" | "online" | "hybrid";

type Claim = {
  id: string;
  text: string;
  claim_type: string;
  importance: number;
};

type SearchQuery = {
  claim_id: string;
  query: string;
};

type Evidence = {
  id: string;
  claim_id: string;
  title: string;
  source: string;
  url?: string;
  published_at: string;
  snippet: string;
  stance: Stance;
  source_quality: number;
  relevance: number;
  freshness: number;
  quality_summary: string;
  quality_reasons: string[];
};

type Assessment = {
  claim: Claim;
  queries: SearchQuery[];
  evidence: Evidence[];
  verdict: Verdict;
  confidence: number;
  rationale: string;
};

type AgentStep = {
  name: string;
  status: string;
  detail: string;
};

type VerifyResponse = {
  input_text: string;
  retrieval_mode: RetrievalMode;
  claims: Claim[];
  assessments: Assessment[];
  report_markdown: string;
  steps: AgentStep[];
};

const demoText =
  "Transformer 最早由 Google 提出，并且已经完全取代 RNN。某模型在 MMLU 上超过 GPT-4，并且已经被多家医院用于临床诊断。RAG 通过检索外部知识来增强生成模型。";

const apiBase = import.meta.env.VITE_API_BASE ?? "http://127.0.0.1:8000";

const retrievalModeText: Record<RetrievalMode, string> = {
  demo: "稳定演示",
  online: "联网检索",
  hybrid: "混合模式",
};

const retrievalModeHint: Record<RetrievalMode, string> = {
  demo: "只使用内置证据库，适合录屏和现场演示。",
  online: "只使用公开在线来源，结果更真实但受网络影响。",
  hybrid: "先用内置证据保证稳定，再补充在线来源。",
};

const verdictText: Record<Verdict, string> = {
  verified: "可信",
  mostly_supported: "基本可信",
  partially_supported: "部分可信",
  insufficient: "证据不足",
  likely_false: "可能错误",
};

const stanceText: Record<Stance, string> = {
  support: "支持",
  refute: "反驳",
  partial: "部分支持",
  insufficient: "证据不足",
};

const claimTypeText: Record<string, string> = {
  metric: "数据指标",
  paper_finding: "论文结论",
  institution_statement: "机构/产品声明",
  causal_or_generalized: "因果/泛化判断",
  factual_statement: "事实陈述",
  general_statement: "综合陈述",
};

const stepText: Record<string, string> = {
  "Parse input": "理解输入",
  "LLM enhancement": "千问增强",
  "Extract claims": "抽取断言",
  "Generate queries": "生成检索式",
  "Retrieve evidence": "检索证据",
  "Assess evidence": "评估证据",
  "Write report": "生成报告",
  Stopped: "已停止",
};

function App() {
  const [text, setText] = React.useState(demoText);
  const [data, setData] = React.useState<VerifyResponse | null>(null);
  const [selectedClaimId, setSelectedClaimId] = React.useState<string>("");
  const [retrievalMode, setRetrievalMode] = React.useState<RetrievalMode>("demo");
  const [sourceUrl, setSourceUrl] = React.useState("");
  const [loading, setLoading] = React.useState(false);
  const [liveSteps, setLiveSteps] = React.useState<AgentStep[]>([]);
  const [error, setError] = React.useState("");
  const fileInputRef = React.useRef<HTMLInputElement | null>(null);
  const abortRef = React.useRef<AbortController | null>(null);

  const selectedAssessment =
    data?.assessments.find((item) => item.claim.id === selectedClaimId) ?? data?.assessments[0];

  async function runVerify() {
    const normalizedUrl = normalizeUrl(sourceUrl);
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setLoading(true);
    setData(null);
    setSelectedClaimId("");
    setLiveSteps([]);
    setError("");
    try {
      const res = await fetch(`${apiBase}/api/verify/stream`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: controller.signal,
        body: JSON.stringify({
          text,
          retrieval_mode: retrievalMode,
          source_url: normalizedUrl,
        }),
      });
      if (!res.ok) {
        if (res.status === 422) {
          throw new Error("INVALID_INPUT");
        }
        throw new Error("API_DOWN");
      }
      if (!res.body) {
        throw new Error("API_DOWN");
      }
      const payload = await readVerifyStream(res.body);
      setData(payload);
      setSelectedClaimId(payload.claims[0]?.id ?? "");
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        setLiveSteps((current) => [
          ...current,
          { name: "Stopped", status: "stopped", detail: "用户已停止本次核验。" },
        ]);
        return;
      }
      setError(err instanceof Error && err.message === "INVALID_INPUT"
        ? "输入格式不正确，请检查 URL 是否有效。"
        : "后端服务暂不可用，请确认 FastAPI 已在 8000 端口启动。");
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
      }
      setLoading(false);
    }
  }

  function stopVerify() {
    abortRef.current?.abort();
  }

  async function readVerifyStream(body: ReadableStream<Uint8Array>) {
    const reader = body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let result: VerifyResponse | null = null;
    while (true) {
      const { value, done } = await reader.read();
      buffer += decoder.decode(value ?? new Uint8Array(), { stream: !done });
      const parts = buffer.split("\n\n");
      buffer = parts.pop() ?? "";
      for (const part of parts) {
        const event = parseSseEvent(part);
        if (!event) {
          continue;
        }
        if (event.type === "step") {
          setLiveSteps((current) => [...current, event.payload as AgentStep]);
        }
        if (event.type === "result") {
          result = event.payload as VerifyResponse;
        }
        if (event.type === "error") {
          throw new Error("API_DOWN");
        }
      }
      if (done) {
        break;
      }
    }
    if (!result) {
      throw new Error("API_DOWN");
    }
    return result;
  }

  async function importTextFile(file: File) {
    const maxBytes = 2_000_000;
    if (file.size > maxBytes) {
      setError("文件过大，请先上传 2MB 以内的文件。");
      return;
    }
    try {
      const form = new FormData();
      form.append("file", file);
      const res = await fetch(`${apiBase}/api/extract-file`, {
        method: "POST",
        body: form,
      });
      const payload = (await res.json()) as { status: string; message: string; text: string };
      if (payload.status !== "ok") {
        setError(payload.message || "文件解析失败。");
        return;
      }
      setText(payload.text);
      setError("");
    } catch {
      setError("文件读取失败，请换一个文本文件再试。");
    } finally {
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
    }
  }

  React.useEffect(() => {
    void runVerify();
  }, []);

  return (
    <main className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">
            <ShieldCheck size={22} />
          </div>
          <div>
            <h1>ClaimLens</h1>
            <p>多源信息核验与证据组织系统</p>
          </div>
        </div>
        <div className="topbar-actions">
          {loading && (
            <button className="stop-button" onClick={stopVerify} type="button">
              停止核验
            </button>
          )}
          <button
            className="primary-button"
            onClick={runVerify}
            disabled={loading || (text.trim().length === 0 && sourceUrl.trim().length === 0)}
          >
            {loading ? <Loader2 className="spin" size={18} /> : <Radar size={18} />}
            开始核验
          </button>
        </div>
      </header>

      <section className="workspace">
        <aside className="input-pane">
          <div className="pane-title">
            <FileText size={18} />
            待核验文本
          </div>
          <textarea value={text} onChange={(event) => setText(event.target.value)} />
          <div className="input-actions">
            <button onClick={() => setText(demoText)}>载入示例</button>
            <button onClick={() => fileInputRef.current?.click()} type="button">
              <Upload size={14} />
              导入文件
            </button>
            <span>{text.length} 字</span>
          </div>
          <input
            accept=".txt,.md,.csv,.json,.log,.tsv,.pdf,.doc,.docx,text/*"
            className="hidden-file-input"
            onChange={(event) => {
              const file = event.target.files?.[0];
              if (file) {
                void importTextFile(file);
              }
            }}
            ref={fileInputRef}
            type="file"
          />
          <div className="url-panel">
            <label htmlFor="source-url">
              <Link size={15} />
              来源 URL
            </label>
            <input
              id="source-url"
              onChange={(event) => setSourceUrl(event.target.value)}
              placeholder="https://example.com/article"
              type="url"
              value={sourceUrl}
            />
          </div>
          <div className="mode-panel">
            <div className="mode-title">检索模式</div>
            <div className="segmented-control">
              {(["hybrid", "demo", "online"] as RetrievalMode[]).map((mode) => (
                <button
                  className={retrievalMode === mode ? "active" : ""}
                  key={mode}
                  onClick={() => setRetrievalMode(mode)}
                  type="button"
                >
                  {retrievalModeText[mode]}
                </button>
              ))}
            </div>
            <p>{retrievalModeHint[retrievalMode]}</p>
          </div>
          {error && (
            <div className="error-box">
              <AlertTriangle size={16} />
              {error}
            </div>
          )}

          <AgentTimeline
            loading={loading}
            steps={loading ? liveSteps : data?.steps ?? []}
          />
        </aside>

        <section className="analysis-pane">
          <div className="summary-strip">
            <Metric label="断言" value={data?.claims.length ?? 0} />
            <Metric
              label="证据"
              value={data?.assessments.reduce((sum, item) => sum + item.evidence.length, 0) ?? 0}
            />
            <Metric
              label="平均置信度"
              value={
                data?.assessments.length
                  ? `${Math.round(
                      data.assessments.reduce((sum, item) => sum + item.confidence, 0) /
                        data.assessments.length,
                    )}%`
                  : "0%"
              }
            />
            <Metric label="模式" value={data ? retrievalModeText[data.retrieval_mode] : retrievalModeText[retrievalMode]} />
          </div>

          <div className="main-grid">
            <div className="claims-column">
              <div className="pane-title">
                <ClipboardCheck size={18} />
                断言列表
              </div>
              <div className="claim-list">
                {data?.assessments.map((assessment, index) => (
                  <button
                    key={assessment.claim.id}
                    className={`claim-item ${selectedAssessment?.claim.id === assessment.claim.id ? "active" : ""}`}
                    onClick={() => setSelectedClaimId(assessment.claim.id)}
                  >
                    <span className={`verdict-dot ${assessment.verdict}`} />
                    <strong>断言 {index + 1}</strong>
                    <p>{assessment.claim.text}</p>
                    <small>
                      {claimTypeText[assessment.claim.claim_type] ?? assessment.claim.claim_type} ·{" "}
                      {verdictText[assessment.verdict]} · {assessment.confidence}%
                    </small>
                  </button>
                ))}
              </div>
            </div>

            <div className="evidence-column">
              {selectedAssessment ? (
                <AssessmentView assessment={selectedAssessment} />
              ) : (
                <div className="empty-state">
                  <Sparkles size={28} />
                  输入文本后开始核验
                </div>
              )}
            </div>
          </div>
        </section>

        <aside className="report-pane">
          <div className="pane-title">
            <Search size={18} />
            核验报告
          </div>
          <MarkdownReport markdown={data?.report_markdown ?? "报告生成后会显示在这里。"} />
        </aside>
      </section>
    </main>
  );
}

function normalizeUrl(value: string) {
  const trimmed = value.trim();
  if (!trimmed) {
    return null;
  }
  if (/^https?:\/\//i.test(trimmed)) {
    return trimmed;
  }
  return `https://${trimmed}`;
}

function parseSseEvent(chunk: string) {
  const eventLine = chunk.split("\n").find((line) => line.startsWith("event:"));
  const dataLine = chunk.split("\n").find((line) => line.startsWith("data:"));
  if (!eventLine || !dataLine) {
    return null;
  }
  return {
    type: eventLine.replace("event:", "").trim(),
    payload: JSON.parse(dataLine.replace("data:", "").trim()) as unknown,
  };
}

function MarkdownReport({ markdown }: { markdown: string }) {
  return <div className="markdown-report">{renderMarkdown(markdown)}</div>;
}

function renderMarkdown(markdown: string) {
  const lines = markdown.split("\n");
  const nodes: React.ReactNode[] = [];
  let listItems: React.ReactNode[] = [];

  function flushList() {
    if (listItems.length > 0) {
      nodes.push(<ul key={`ul-${nodes.length}`}>{listItems}</ul>);
      listItems = [];
    }
  }

  lines.forEach((line, index) => {
    const trimmed = line.trim();
    if (!trimmed) {
      flushList();
      return;
    }
    if (trimmed.startsWith("### ")) {
      flushList();
      nodes.push(<h3 key={index}>{renderInline(trimmed.slice(4))}</h3>);
      return;
    }
    if (trimmed.startsWith("## ")) {
      flushList();
      nodes.push(<h2 key={index}>{renderInline(trimmed.slice(3))}</h2>);
      return;
    }
    if (trimmed.startsWith("# ")) {
      flushList();
      nodes.push(<h1 key={index}>{renderInline(trimmed.slice(2))}</h1>);
      return;
    }
    if (trimmed.startsWith("- ")) {
      listItems.push(<li key={index}>{renderInline(trimmed.slice(2))}</li>);
      return;
    }
    flushList();
    nodes.push(<p key={index}>{renderInline(trimmed)}</p>);
  });
  flushList();
  return nodes;
}

function renderInline(text: string) {
  const urlPattern = /(https?:\/\/[^\s，。)）]+|www\.[^\s，。)）]+)/g;
  const parts = text.split(urlPattern);
  return parts.map((part, index) => {
    if (/^(https?:\/\/|www\.)/.test(part)) {
      const href = part.startsWith("http") ? part : `https://${part}`;
      return (
        <a href={href} key={index} rel="noreferrer" target="_blank">
          {part}
        </a>
      );
    }
    return <React.Fragment key={index}>{part}</React.Fragment>;
  });
}

function Metric({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="metric">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function AgentTimeline({
  steps,
  loading,
}: {
  steps: AgentStep[];
  loading: boolean;
}) {
  return (
    <div className="timeline-panel">
      <div className="pane-title">
        <Radar size={18} />
        Agent 执行轨迹
      </div>
      <div className="timeline">
        {steps.map((step, index) => {
          const state = step.status === "stopped" ? "stopped" : loading && index === steps.length - 1 ? "active" : "done";
          return (
          <div className={`timeline-step ${state}`} key={step.name}>
            {state === "active" ? <Loader2 className="spin" size={16} /> : <CheckCircle2 size={16} />}
            <div>
              <strong>{stepText[step.name] ?? step.name}</strong>
              <p>{state === "active" ? activeStepDetail(step.name) : step.detail}</p>
            </div>
          </div>
          );
        })}
        {loading && steps.length === 0 && (
          <div className="timeline-step active">
            <Loader2 className="spin" size={16} />
            <div>
              <strong>连接后端</strong>
              <p>正在建立实时核验进度流。</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function activeStepDetail(stepName: string) {
  return {
    "Parse input": "正在读取输入并准备核验任务。",
    "LLM enhancement": "正在调用千问辅助理解断言和检索意图。",
    "Extract claims": "正在抽取可核验的原子断言。",
    "Generate queries": "正在生成中英文检索式。",
    "Retrieve evidence": "正在检索公开来源和基础证据库。",
    "Assess evidence": "正在判断证据支持、反驳或信息不足。",
    "Write report": "正在组织带引用的核验报告。",
  }[stepName] ?? "正在执行该步骤。";
}

function AssessmentView({ assessment }: { assessment: Assessment }) {
  const supportingEvidence = assessment.evidence.filter((ev) => ev.stance === "support");
  const challengingEvidence = assessment.evidence.filter((ev) => ev.stance === "refute" || ev.stance === "partial");
  const insufficientEvidence = assessment.evidence.filter((ev) => ev.stance === "insufficient");

  return (
    <div className="assessment-view">
      <div className="assessment-header">
        <div>
          <span className="eyebrow">{claimTypeText[assessment.claim.claim_type] ?? assessment.claim.claim_type}</span>
          <h2>{assessment.claim.text}</h2>
        </div>
        <div className={`verdict-badge ${assessment.verdict}`}>
          {verdictText[assessment.verdict]}
          <strong>{assessment.confidence}%</strong>
        </div>
      </div>

      <div className="rationale">{assessment.rationale}</div>
      <FeedbackBar assessment={assessment} />

      <ConflictMeter evidence={assessment.evidence} />

      <div className="query-row">
        {assessment.queries.map((query) => (
          <span key={query.query}>{query.query}</span>
        ))}
      </div>

      <div className="evidence-columns">
        <EvidenceGroup title="支持证据" evidence={supportingEvidence} emptyText="暂未找到直接支持证据" />
        <EvidenceGroup title="反驳与限制" evidence={challengingEvidence} emptyText="暂未发现明显反驳或限制" />
        <EvidenceGroup title="信息不足" evidence={insufficientEvidence} emptyText="暂无低相关证据" />
      </div>
    </div>
  );
}

function FeedbackBar({ assessment }: { assessment: Assessment }) {
  const [sent, setSent] = React.useState("");

  async function send(useful: boolean) {
    await fetch(`${apiBase}/api/feedback`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        claim_id: assessment.claim.id,
        verdict: assessment.verdict,
        useful,
        comment: "",
      }),
    }).catch(() => undefined);
    setSent(useful ? "已记录：结论有帮助" : "已记录：需要改进");
  }

  return (
    <div className="feedback-bar">
      <span>这条核验结果有帮助吗？</span>
      <button onClick={() => void send(true)} type="button">
        <ThumbsUp size={14} />
        有帮助
      </button>
      <button onClick={() => void send(false)} type="button">
        <ThumbsDown size={14} />
        不准确
      </button>
      {sent && <strong>{sent}</strong>}
    </div>
  );
}

function ConflictMeter({ evidence }: { evidence: Evidence[] }) {
  const total = Math.max(1, evidence.length);
  const counts: Record<Stance, number> = {
    support: evidence.filter((ev) => ev.stance === "support").length,
    refute: evidence.filter((ev) => ev.stance === "refute").length,
    partial: evidence.filter((ev) => ev.stance === "partial").length,
    insufficient: evidence.filter((ev) => ev.stance === "insufficient").length,
  };
  return (
    <div className="conflict-meter">
      <div className="meter-title">
        <span>证据冲突概览</span>
        <strong>{evidence.length} 条证据</strong>
      </div>
      <div className="stance-bar" aria-label="证据立场分布">
        {(["support", "refute", "partial", "insufficient"] as Stance[]).map((stance) => (
          <span className={stance} key={stance} style={{ flexGrow: counts[stance] / total }} />
        ))}
      </div>
      <div className="stance-legend">
        {(["support", "refute", "partial", "insufficient"] as Stance[]).map((stance) => (
          <span key={stance}>
            <i className={stance} />
            {stanceText[stance]} {counts[stance]}
          </span>
        ))}
      </div>
    </div>
  );
}

function EvidenceGroup({
  title,
  evidence,
  emptyText,
}: {
  title: string;
  evidence: Evidence[];
  emptyText: string;
}) {
  return (
    <section className="evidence-group">
      <div className="evidence-group-title">
        <span>{title}</span>
        <strong>{evidence.length}</strong>
      </div>
      {evidence.length === 0 ? (
        <div className="evidence-empty">{emptyText}</div>
      ) : (
        <div className="evidence-list">
          {evidence.map((ev) => (
            <EvidenceCard evidence={ev} key={ev.id} />
          ))}
        </div>
      )}
    </section>
  );
}

function EvidenceCard({ evidence: ev }: { evidence: Evidence }) {
  return (
    <article className={`evidence-card ${ev.stance}`}>
      <div className="evidence-topline">
        <span>{stanceText[ev.stance]}</span>
        <small>
          {ev.source} · {ev.published_at}
        </small>
      </div>
      <h3>{ev.title}</h3>
      <p>{ev.snippet}</p>
      <div className="score-row">
        <Score label="来源" value={ev.source_quality} />
        <Score label="相关" value={ev.relevance} />
        <Score label="时效" value={ev.freshness} />
      </div>
      {ev.quality_summary && <div className="quality-summary">{ev.quality_summary}</div>}
      {ev.quality_reasons.length > 0 && (
        <ul className="quality-reasons">
          {ev.quality_reasons.map((reason) => (
            <li key={reason}>{reason}</li>
          ))}
        </ul>
      )}
      {ev.url && (
        <a href={ev.url} target="_blank" rel="noreferrer">
          查看来源
        </a>
      )}
    </article>
  );
}

function Score({ label, value }: { label: string; value: number }) {
  return (
    <div className="score">
      <span>{label}</span>
      <meter min="0" max="5" value={value} />
    </div>
  );
}

ReactDOM.createRoot(document.getElementById("root")!).render(<App />);
