import { useState, useRef, useEffect, useCallback } from "react";
import { Loader2, Zap, RotateCcw, Clock, ChevronDown, ChevronUp, ArrowLeft, Home, RefreshCw } from "lucide-react";
import { sendChat, getComparisonHistory, updateProductField, refineProductField } from "../services/api";

// 多产品配色方案
// 向后兼容的 ACCENT 常量（用于 history 等只需要前 4 个颜色的地方）
const ACCENT = [
  { main: "var(--accent-a)", bg: "var(--reco-a-bg)", bd: "var(--reco-a-bd)", label: "机型 A" },
  { main: "var(--accent-b)", bg: "var(--reco-b-bg)", bd: "var(--reco-b-bd)", label: "机型 B" },
  { main: "var(--accent-c)", bg: "var(--reco-c-bg)", bd: "var(--reco-c-bd)", label: "机型 C" },
  { main: "var(--accent-d)", bg: "var(--reco-d-bg)", bd: "var(--reco-d-bd)", label: "机型 D" },
];

// 动态生成产品 key，支持无限数量
function getProductKeys(count) {
  const keys = [];
  for (let i = 0; i < count; i++) {
    if (i < 26) {
      keys.push(String.fromCharCode(97 + i)); // a-z
    } else {
      keys.push(String.fromCharCode(97 + Math.floor(i / 26) - 1) + String.fromCharCode(97 + (i % 26)));
    }
  }
  return keys;
}

// 颜色循环，超过 4 个产品时复用
function getAccent(index) {
  const ACCENTS = [
    { main: "var(--accent-a)", bg: "var(--reco-a-bg)", bd: "var(--reco-a-bd)", label: "机型 A" },
    { main: "var(--accent-b)", bg: "var(--reco-b-bg)", bd: "var(--reco-b-bd)", label: "机型 B" },
    { main: "var(--accent-c)", bg: "var(--reco-c-bg)", bd: "var(--reco-c-bd)", label: "机型 C" },
    { main: "var(--accent-d)", bg: "var(--reco-d-bg)", bd: "var(--reco-d-bd)", label: "机型 D" },
  ];
  return ACCENTS[index % ACCENTS.length];
}

const MAX_PRODUCTS = 20; // 软上限，可调

const SPEC_LABELS = {
  release_date: "发售时间",
  cpu_model: "CPU",
  chipset: "CPU",
  gpu_model: "GPU",
  benchmark: "Geekbench 6",
  geekbench6: "Geekbench 6",
  antutu_score: "AnTuTu",
  antutu: "AnTuTu",
  dimensions: "手机尺寸",
  weight: "重量",
  screen_size: "屏幕",
  display: "屏幕",
  camera_specs: "摄像头",
  camera: "摄像头",
  battery: "电池",
  charging: "充电",
  ram: "内存",
  storage: "存储",
  os: "操作系统",
};

const getSpecLabel = (spec) => SPEC_LABELS[spec.key] || spec.label || spec.key;

export default function ComparisonPage() {
  const [theme, setTheme] = useState("light");
  const [inputs, setInputs] = useState(["", ""]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);
  const [historyOpen, setHistoryOpen] = useState(true);
  const [page, setPage] = useState("home"); // "home" | "result" | "history-detail"
  const inputRefs = useRef([]);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
  }, [theme]);

  const fetchHistory = useCallback(async () => {
    try {
      const data = await getComparisonHistory(50);
      setHistory(data || []);
    } catch {}
  }, []);

  useEffect(() => { fetchHistory(); }, [fetchHistory]);

  const toggleTheme = () => setTheme((t) => (t === "dark" ? "light" : "dark"));

  const runCompare = async (names, forceRefresh = false) => {
    setLoading(true);
    setError(null);
    setResult(null);

    try {
      const query = names.length === 2
        ? `对比 ${names[0]} 和 ${names[1]}`
        : `对比 ${names.join("、")}`;

      const data = await sendChat(query, { forceRefresh });

      if (data.success && data.result) {
        setResult({
          ...data.result,
          _from_cache: data.from_cache,
          _cached_at: data.cached_at,
        });
        // 同步 inputs 为实际对比的产品名
        const resultNames = data.result.product_names || names;
        setInputs(resultNames.length > inputs.length ? resultNames : [...resultNames, ...inputs.slice(resultNames.length)].slice(0, Math.max(inputs.length, resultNames.length)));
        setPage("result");
        fetchHistory();
        window.scrollTo({ top: 0, behavior: "smooth" });
      } else {
        setError(data.error || "对比失败，请重试");
      }
    } catch (err) {
      setError(err.message || "网络请求失败");
    } finally {
      setLoading(false);
    }
  };

  const handleCompare = async () => {
    const names = inputs.map((s) => s.trim()).filter(Boolean);
    if (names.length < 2) return;
    runCompare(names, false);
  };

  const handleRefreshCompare = () => {
    const names = result?.product_names || inputs.map((s) => s.trim()).filter(Boolean);
    if (names.length < 2) return;
    setInputs(names);
    runCompare(names, true);
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleCompare();
    }
  };

  const addInput = () => {
    if (inputs.length < MAX_PRODUCTS) {
      setInputs([...inputs, ""]);
    }
  };

  const updateInput = (index, value) => {
    const next = [...inputs];
    next[index] = value;
    setInputs(next);
  };

  const goHome = () => {
    setResult(null);
    setError(null);
    setPage("home");
    // 保留用户输入的产品名，不重置
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const goBack = () => {
    if (page === "result" || page === "history-detail") {
      setResult(null);
      setPage("home");
      // 保留 inputs，不重置
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  };

  const loadHistory = (record) => {
    const res = record.result_json;
    if (res) {
      setResult(res);
      // 历史产品数可能超过当前 inputs，扩展 inputs
      const names = res.product_names || [];
      setInputs(names.length > inputs.length ? names : [...names, ...inputs.slice(names.length)].slice(0, Math.max(inputs.length, names.length)));
      setPage("history-detail");
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  };

  const productCount = result?.product_names?.length || inputs.length;

  return (
    <div className="container">
      {/* Top Bar */}
      <div className="topbar">
        <div
          className="logo"
          onClick={goHome}
          style={{ cursor: "pointer" }}
          title="返回首页"
        >
          <Zap size={14} style={{ display: "inline", marginRight: 6, verticalAlign: "middle" }} />
          Gaming<span>Gear</span> Hub
        </div>
        <div className="topbar-right">
          {page !== "home" && (
            <button className="btn-topbar" onClick={goBack} title="返回首页">
              <ArrowLeft size={13} />
              <span>返回</span>
            </button>
          )}
          <div className="tag-live">DeepSeek 内置搜索</div>
          <a className="btn-topbar" href="/bench" style={{ textDecoration: "none" }}
             title="打开 Bench Pipeline 工作台">工作台</a>
          <div className="theme-toggle" onClick={toggleTheme} title="切换主题">
            <span className="toggle-icon toggle-sun">☀️</span>
            <div className="toggle-track"><div className="toggle-knob" /></div>
            <span className="toggle-icon toggle-moon">🌙</span>
          </div>
        </div>
      </div>

      {/* Hero */}
      <div className="hero">
        <div className="hero-eyebrow">产品参数对比 · AI 智能分析</div>
        <h1 className="hero-title">
          {result ? (
            result.product_names.map((name, i) => (
              <span key={i}>
                {i > 0 && <span className="vs">vs</span>}
                <span style={{ color: getAccent(i).main }}>{name}</span>
              </span>
            ))
          ) : (
            <>
              <span style={{ color: "var(--accent-a)" }}>产品 A</span>
              <span className="vs">vs</span>
              <span style={{ color: "var(--accent-b)" }}>产品 B</span>
            </>
          )}
        </h1>
      </div>

      {/* Search Row - 首页始终显示，结果页折叠 */}
      {page === "home" && (
        <div style={{ marginBottom: "1.5rem" }}>
          <div className="search-row" style={{
            gridTemplateColumns: inputs.length <= 2
              ? "1fr auto 1fr"
              : inputs.length === 3
                ? "1fr auto 1fr auto 1fr"
                : `repeat(${inputs.length}, 1fr)`.split("").length > 0
                  ? Array(inputs.length).fill("1fr").join(" auto ").replace(/ auto $/, "")
                  : "1fr",
            marginBottom: 10,
          }}>
            {inputs.map((val, i) => (
              <span key={i} style={{ display: "contents" }}>
                {i > 0 && <div className="vs-divider">VS</div>}
                <input
                  ref={(el) => (inputRefs.current[i] = el)}
                  className="search-input"
                  type="text"
                  placeholder={`产品 ${String.fromCharCode(65 + i)}`}
                  value={val}
                  onChange={(e) => updateInput(i, e.target.value)}
                  onKeyDown={handleKeyDown}
                  style={{ borderColor: getAccent(i).main }}
                />
              </span>
            ))}
          </div>
          <div style={{ display: "flex", justifyContent: "center" }}>
            <button className="btn-compare" onClick={handleCompare} disabled={loading}>
              {loading ? <Loader2 size={14} className="animate-spin" /> : "开始对比"}
            </button>
          </div>
        </div>
      )}

      {/* Add product button */}
      {inputs.length < MAX_PRODUCTS && page === "home" && (
        <button className="btn-add-product" onClick={addInput}>
          + 添加产品（已有 {inputs.length} 个）
        </button>
      )}

      {/* History */}
      {page === "home" && !loading && history.length > 0 && (
        <div className="history-section">
          <div className="history-header" onClick={() => setHistoryOpen(!historyOpen)}>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <Clock size={13} style={{ color: "var(--text-muted)" }} />
              <span className="history-title">历史对比</span>
              <span className="history-count">{history.length}</span>
            </div>
            {historyOpen ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
          </div>
          {historyOpen && (
            <div className="history-list">
              {history.map((record) => {
                const names = record.product_names || [];
                const date = record.created_at ? new Date(record.created_at).toLocaleDateString("zh-CN") : "";
                return (
                  <div
                    key={record.id}
                    className="history-item"
                    onClick={() => loadHistory(record)}
                  >
                    <div className="history-item-names">
                      {names.map((n, i) => (
                        <span key={i}>
                          {i > 0 && <span className="history-vs">vs</span>}
                          <span style={{ color: getAccent(i).main || "var(--text)" }}>{n}</span>
                        </span>
                      ))}
                    </div>
                    <div className="history-item-meta">
                      <span className="history-item-date">{date}</span>
                      <span className="history-item-query">{record.query_text}</span>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Error */}
      {error && (
        <div className="error-banner">
          <span>⚠️ {error}</span>
          <button onClick={() => setError(null)}>✕</button>
        </div>
      )}

      {/* Loading */}
      {loading && (
        <div className="loading-state">
          <div className="loading-dots">
            <span /><span /><span />
          </div>
          <p>正在搜索产品参数和跑分数据...</p>
          <p className="loading-hint">多轮搜索 + AI 提取，可能需要 30-60 秒</p>
        </div>
      )}

      {/* Results */}
      {result && !loading && (
        <ComparisonResult
          result={result}
          onReset={goHome}
          onRefresh={handleRefreshCompare}
          onBack={goBack}
          fromHistory={page === "history-detail"}
        />
      )}
    </div>
  );
}


function ComparisonResult({ result, onReset, onRefresh, onBack, fromHistory }) {
  const {
    product_names = [],
    overview = {},
    specs: initialSpecs = [],
    pros_cons = {},
    scores = [],
    verdict = {},
    warnings = [],
    source = "DeepSeek Web Search · P3F PG",
  } = result;

  const count = product_names.length;
  const productKeys = getProductKeys(count);

  // specs 移入本地 state，支持编辑
  const [specs, setSpecs] = useState(initialSpecs);
  const [editCell, setEditCell] = useState(null); // { rowIdx, key }
  const [editValue, setEditValue] = useState("");
  const editRef = useRef(null);
  const [refining, setRefining] = useState(false);

  // 编辑时自动聚焦
  useEffect(() => {
    if (editCell && editRef.current) {
      editRef.current.focus();
      editRef.current.select();
    }
  }, [editCell]);

  const handleAiRefine = async () => {
    if (!editCell || refining) return;
    const { rowIdx, key } = editCell;
    const spec = specs[rowIdx];
    const specKey = spec.key;
    const productName = product_names[productKeys.indexOf(key)];
    if (!productName || !specKey) return;

    setRefining(true);
    try {
      const res = await refineProductField(productName, specKey);
      if (res.success && res.value) {
        setSpecs(prev => {
          const next = [...prev];
          next[rowIdx] = { ...next[rowIdx], [key]: res.value };
          return next;
        });
        setEditCell(null);
      } else {
        alert(res.error || "AI 修正失败");
      }
    } catch (err) {
      alert(err.message || "AI 修正失败");
    } finally {
      setRefining(false);
    }
  };

  const handleCellDoubleClick = (rowIdx, key, currentValue) => {
    if (key === "label" || key === "pros" || key === "cons") return;
    setEditCell({ rowIdx, key });
    setEditValue(currentValue === "未查到" ? "" : currentValue || "");
  };

  const handleEditSave = async () => {
    if (!editCell) return;
    const { rowIdx, key } = editCell;
    const spec = specs[rowIdx];
    const specKey = spec.key;
    const productName = product_names[productKeys.indexOf(key)];
    const value = editValue.trim();

    // 更新本地 state
    setSpecs(prev => {
      const next = [...prev];
      next[rowIdx] = { ...next[rowIdx], [key]: value || "未查到" };
      return next;
    });
    setEditCell(null);

    // 保存到后端
    if (productName && specKey && value) {
      try {
        await updateProductField(productName, specKey, value);
        console.log(`[Edit] 已保存: ${productName}.${specKey} = ${value}`);
      } catch (err) {
        console.error("[Edit] 保存失败:", err.message);
      }
    }
  };

  const handleEditKeyDown = (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      handleEditSave();
    } else if (e.key === "Escape") {
      setEditCell(null);
    }
  };

  return (
    <>
      {/* Action Bar */}
      <div className="action-bar">
        <button className="btn-action" onClick={onBack} title="返回首页">
          <Home size={13} />
          <span>首页</span>
        </button>
        <div className="action-bar-right">
          <button className="btn-action" onClick={onRefresh} title="重新对比（刷新数据）">
            <RefreshCw size={13} />
            <span>重新对比</span>
          </button>
          <button className="btn-action btn-action-primary" onClick={onReset} title="新建对比">
            <RotateCcw size={13} />
            <span>新建对比</span>
          </button>
        </div>
      </div>

      {/* Variant warning */}
      {warnings.length > 0 && (
        <div className="variant-warning">
          {warnings.map((w, i) => <div key={i}>⚠️ {w}</div>)}
        </div>
      )}

      {/* Overview Cards */}
      <div className="overview-grid" style={{ gridTemplateColumns: `repeat(${Math.min(count, 4)}, 1fr)` }}>
        {productKeys.map((key, i) => {
          const info = overview[key] || {};
          return (
            <div key={key} className={`phone-card card-${key}`}>
              <div className="card-label" style={{ color: getAccent(i).main }}>
                {getAccent(i).label}
              </div>
              <div className="card-name">{info.name || product_names[i]}</div>
              <div className="card-chips">
                {(info.chips || []).map((chip, j) => (
                  <span key={j} className="chip">{chip}</span>
                ))}
              </div>
            </div>
          );
        })}
      </div>

      {/* Specs Table */}
      {specs.length > 0 && (
        <>
          <SectionHead label="参数对比" />
          <table className="cmp-table">
            <thead>
              <tr>
                <th>参数</th>
                {productKeys.map((key, i) => (
                  <th key={key} style={{ color: getAccent(i).main }}>
                    {overview[key]?.name || product_names[i]}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {specs.map((spec, idx) => (
                <tr key={idx}>
                  <td>{getSpecLabel(spec)}</td>
                  {productKeys.map((key, i) => {
                    const val = spec[key] || "未查到";
                    const isWinner = spec.winner === key;
                    const isEditing = editCell?.rowIdx === idx && editCell?.key === key;
                    return (
                      <td
                        key={key}
                        className={`${isWinner ? `win win-${key}` : ""} ${isEditing ? "editing" : ""}`}
                        onDoubleClick={() => handleCellDoubleClick(idx, key, spec[key])}
                        title="双击编辑"
                      >
                        {isEditing ? (
                          <div className="cell-edit-wrap">
                            <input
                              ref={editRef}
                              className="cell-edit-input"
                              value={editValue}
                              onChange={(e) => setEditValue(e.target.value)}
                              onKeyDown={handleEditKeyDown}
                              placeholder="输入新值..."
                            />
                            <div className="cell-edit-actions">
                              <button
                                className="cell-btn cell-btn-ai"
                                onMouseDown={(e) => { e.preventDefault(); handleAiRefine(); }}
                                disabled={refining}
                                title="AI 重新搜索修正"
                              >
                                {refining ? "⏳" : "🤖"}
                              </button>
                              <button
                                className="cell-btn cell-btn-save"
                                onMouseDown={(e) => { e.preventDefault(); handleEditSave(); }}
                                title="保存"
                              >
                                ✓
                              </button>
                              <button
                                className="cell-btn cell-btn-cancel"
                                onMouseDown={(e) => { e.preventDefault(); setEditCell(null); }}
                                title="取消"
                              >
                                ✕
                              </button>
                            </div>
                          </div>
                        ) : (
                          val
                        )}
                      </td>
                    );
                  })}
                </tr>
              ))}

              {/* Pros row */}
              {Object.keys(pros_cons).length > 0 && (
                <tr>
                  <td>优点</td>
                  {productKeys.map((key, i) => (
                    <td key={key}>
                      <div className="tags">
                        {(pros_cons[key]?.pros || []).map((p, j) => (
                          <span key={j} className="tag tag-pro">{p}</span>
                        ))}
                      </div>
                    </td>
                  ))}
                </tr>
              )}

              {/* Cons row */}
              {Object.keys(pros_cons).length > 0 && (
                <tr>
                  <td>缺点</td>
                  {productKeys.map((key, i) => (
                    <td key={key}>
                      <div className="tags">
                        {(pros_cons[key]?.cons || []).map((c, j) => (
                          <span key={j} className="tag tag-con">{c}</span>
                        ))}
                      </div>
                    </td>
                  ))}
                </tr>
              )}
            </tbody>
          </table>
        </>
      )}

      {/* Score Bars */}
      {scores.length > 0 && (
        <>
          <SectionHead label="维度评分" />
          <div className="score-section">
            <div className="score-legend">
              {productKeys.map((key, i) => (
                <div key={key} className="legend-item">
                  <div className="legend-dot" style={{ background: getAccent(i).main }} />
                  {overview[key]?.name || product_names[i]}
                </div>
              ))}
            </div>
            {scores.map((s, idx) => (
              <div key={idx} className="score-item">
                <div className="score-meta">
                  <span className="score-name">{s.dimension}</span>
                  <span className="score-nums">
                    {productKeys.map((key, i) => (
                      <span key={key}>
                        {i > 0 && " · "}
                        <span style={{ color: getAccent(i).main }}>{s[key] ?? "—"}</span>
                      </span>
                    ))}
                  </span>
                </div>
                {productKeys.map((key, i) => (
                  <div key={key} className="track">
                    <div
                      className="bar"
                      style={{
                        width: `${s[key] || 0}%`,
                        background: getAccent(i).main,
                        opacity: i === 0 ? 0.85 : 0.7,
                        top: i > 0 ? `${i * 5}px` : 0,
                      }}
                    />
                  </div>
                ))}
              </div>
            ))}
          </div>
        </>
      )}

      {/* Verdict */}
      {verdict.text && (
        <>
          <SectionHead label="AI 综合评价" />
          <div className="verdict">
            <div className="verdict-eyebrow">LLM 生成 · DeepSeek V4.1 Flash</div>
            <div
              className="verdict-text"
              dangerouslySetInnerHTML={{ __html: verdict.text }}
            />
            {(verdict.recommendation_a || verdict.recommendation_b) && (
              <div className="verdict-reco" style={{ gridTemplateColumns: `repeat(${Math.min(count, 4)}, 1fr)` }}>
                {productKeys.map((key, i) => {
                  const recoKey = `recommendation_${key}`;
                  const reco = verdict[recoKey];
                  if (!reco) return null;
                  return (
                    <div key={key} className={`reco-box box-${key}`}>
                      <div className="reco-label" style={{ color: getAccent(i).main }}>
                        选 {overview[key]?.name || product_names[i]} 如果
                      </div>
                      <div className="reco-text">{reco}</div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </>
      )}

      {/* Source Footer */}
      <div className="source-row">
        <div className="source-dot" />
        <span>数据来源：{source}</span>
        <span className="source-sep">·</span>
        <span>结构化提取：DeepSeek V4.1 Flash</span>
        <span className="source-sep">·</span>
        <span>{result._from_cache ? "缓存命中" : "实时生成"}</span>
      </div>

      {/* Bottom Actions */}
      <div className="bottom-actions">
        <button className="btn-new" onClick={onBack}>
          <Home size={14} style={{ marginRight: 6 }} />
          返回首页
        </button>
        <button className="btn-new" onClick={onRefresh}>
          <RefreshCw size={14} style={{ marginRight: 6 }} />
          重新对比
        </button>
        <button className="btn-new" onClick={onReset}>
          <RotateCcw size={14} style={{ marginRight: 6 }} />
          新建对比
        </button>
      </div>
    </>
  );
}


function SectionHead({ label }) {
  return (
    <div className="section-head">
      <span className="section-label">{label}</span>
      <div className="section-line" />
    </div>
  );
}
