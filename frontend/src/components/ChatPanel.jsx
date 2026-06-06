import { useState, useRef, useEffect } from "react";
import { Send, Loader2, Trash2, Sparkles, Zap, Database, Search } from "lucide-react";
import { sendChat } from "../services/api";
import MessageBubble from "./MessageBubble";

export default function ChatPanel({ messages, setMessages, addMessage, loading, setLoading }) {
  const [input, setInput] = useState("");
  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSend = async (text) => {
    const msg = (text || input).trim();
    if (!msg || loading) return;
    addMessage({ role: "user", content: msg });
    setInput("");
    setLoading(true);
    try {
      const result = await sendChat(msg);
      addMessage({
        role: "assistant",
        content: result.comparison_markdown || result.error || "未获取到结果",
        products: result.products,
        success: result.success,
        summary: result.summary,
      });
    } catch (err) {
      addMessage({ role: "assistant", content: `请求失败：${err.message}`, success: false });
    } finally {
      setLoading(false);
      inputRef.current?.focus();
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); handleSend(); }
  };

  const isEmpty = messages.length === 0;

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100vh", background: "var(--bg)" }}>
      {/* Header */}
      <header
        style={{
          display: "flex", alignItems: "center", justifyContent: "space-between",
          padding: "0 24px", height: "56px", flexShrink: 0,
          borderBottom: "1px solid var(--border)", background: "var(--bg-card)",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
          <div style={{ width: 32, height: 32, borderRadius: 8, display: "flex", alignItems: "center", justifyContent: "center", background: "linear-gradient(135deg, #2563eb, #7c3aed)" }}>
            <Zap size={16} color="white" />
          </div>
          <span style={{ fontWeight: 600, fontSize: 15, color: "var(--text)" }}>P3 Compare</span>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <span style={{ display: "flex", alignItems: "center", gap: 4, fontSize: 11, padding: "4px 10px", borderRadius: 20, background: "var(--accent-light)", color: "var(--accent)" }}>
            <Search size={11} /> Tavily
          </span>
          <span style={{ display: "flex", alignItems: "center", gap: 4, fontSize: 11, padding: "4px 10px", borderRadius: 20, background: "var(--green-light)", color: "var(--green)" }}>
            <Sparkles size={11} /> LangChain
          </span>
          {messages.length > 0 && (
            <button onClick={() => setMessages([])} style={{ padding: 6, borderRadius: 8, border: "none", background: "transparent", color: "var(--text-muted)", cursor: "pointer" }} title="New Chat">
              <Trash2 size={16} />
            </button>
          )}
        </div>
      </header>

      {/* Main area */}
      <div style={{ flex: 1, overflow: "auto", display: "flex", justifyContent: "center" }}>
        <div style={{ width: "100%", maxWidth: 768, padding: isEmpty ? "0 24px" : "32px 24px" }}>
          {isEmpty ? (
            <EmptyState onSend={handleSend} />
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 24 }}>
              {messages.map((msg) => (
                <MessageBubble key={msg.id} message={msg} />
              ))}
              {loading && <LoadingBubble />}
              <div ref={messagesEndRef} />
            </div>
          )}
        </div>
      </div>

      {/* Input */}
      <div style={{ flexShrink: 0, borderTop: "1px solid var(--border)", background: "var(--bg-card)" }}>
        <div style={{ maxWidth: 768, margin: "0 auto", padding: "12px 24px 16px" }}>
          <div className="input-box">
            <textarea
              ref={inputRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="输入产品对比请求..."
              rows={1}
            />
            <button
              onClick={() => handleSend()}
              disabled={!input.trim() || loading}
              style={{
                padding: 8, borderRadius: 12, border: "none", flexShrink: 0,
                background: input.trim() && !loading ? "var(--accent)" : "#e5e7eb",
                color: input.trim() && !loading ? "#fff" : "#9ca3af",
                cursor: input.trim() && !loading ? "pointer" : "default",
                transition: "all 0.15s",
              }}
            >
              {loading ? <Loader2 size={18} className="animate-spin" /> : <Send size={18} />}
            </button>
          </div>
          <p style={{ textAlign: "center", fontSize: 11, marginTop: 8, color: "var(--text-muted)" }}>
            数据来自 Tavily 网络搜索，未搜到的参数标注"未查到"，不会编造
          </p>
        </div>
      </div>
    </div>
  );
}

function EmptyState({ onSend }) {
  const suggestions = [
    { icon: "📱", label: "iPhone 16 vs iPhone 14", text: "对比 iPhone 16 和 iPhone 14 的跑分和参数" },
    { icon: "🔥", label: "小米15 vs 三星S25", text: "小米15和三星S25对比跑分参数" },
    { icon: "🏆", label: "华为Mate 70 vs iPhone 16 Pro", text: "对比华为Mate 70和iPhone 16 Pro" },
    { icon: "💰", label: "Redmi K80 vs 一加13", text: "Redmi K80 和 一加13 哪个好" },
  ];

  return (
    <div className="animate-fade-up" style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", height: "100%", padding: "0 24px" }}>
      <div style={{ width: 64, height: 64, borderRadius: 16, display: "flex", alignItems: "center", justifyContent: "center", marginBottom: 24, background: "linear-gradient(135deg, #2563eb, #7c3aed)", boxShadow: "0 8px 24px rgba(37,99,235,0.25)" }}>
        <Zap size={28} color="white" />
      </div>
      <h1 style={{ fontSize: 24, fontWeight: 700, marginBottom: 8, color: "var(--text)" }}>产品参数对比</h1>
      <p style={{ fontSize: 14, marginBottom: 40, color: "var(--text-sec)" }}>输入产品名称，AI 自动搜索真实参数并生成对比表格</p>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: 12, width: "100%", maxWidth: 480 }}>
        {suggestions.map((s) => (
          <button
            key={s.label}
            onClick={() => onSend(s.text)}
            style={{
              display: "flex", alignItems: "center", gap: 12,
              padding: "14px 16px", borderRadius: 12,
              border: "1px solid var(--border)", background: "var(--bg-card)",
              cursor: "pointer", textAlign: "left", transition: "all 0.15s",
            }}
            onMouseEnter={(e) => { e.currentTarget.style.borderColor = "var(--accent)"; e.currentTarget.style.background = "var(--accent-light)"; }}
            onMouseLeave={(e) => { e.currentTarget.style.borderColor = "var(--border)"; e.currentTarget.style.background = "var(--bg-card)"; }}
          >
            <span style={{ fontSize: 20 }}>{s.icon}</span>
            <span style={{ fontSize: 13, fontWeight: 500, color: "var(--text)" }}>{s.label}</span>
          </button>
        ))}
      </div>

      <div style={{ display: "flex", gap: 24, marginTop: 40 }}>
        {[
          { icon: <Search size={13} />, text: "Tavily 实时搜索" },
          { icon: <Sparkles size={13} />, text: "LangChain 驱动" },
          { icon: <Database size={13} />, text: "自动存入数据库" },
        ].map((f) => (
          <div key={f.text} style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 11, color: "var(--text-muted)" }}>
            {f.icon} {f.text}
          </div>
        ))}
      </div>
    </div>
  );
}

function LoadingBubble() {
  return (
    <div className="animate-fade-up" style={{ display: "flex", gap: 12 }}>
      <div style={{ width: 32, height: 32, borderRadius: "50%", display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0, background: "linear-gradient(135deg, #2563eb, #7c3aed)" }}>
        <Sparkles size={14} color="white" />
      </div>
      <div className="bubble-ai" style={{ padding: "16px 20px" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <div style={{ display: "flex", gap: 6 }}>
            <span className="animate-bounce" style={{ width: 8, height: 8, borderRadius: "50%", background: "var(--accent)", animationDelay: "0ms" }} />
            <span className="animate-bounce" style={{ width: 8, height: 8, borderRadius: "50%", background: "var(--accent)", animationDelay: "150ms" }} />
            <span className="animate-bounce" style={{ width: 8, height: 8, borderRadius: "50%", background: "var(--accent)", animationDelay: "300ms" }} />
          </div>
          <span style={{ fontSize: 14, color: "var(--text-sec)" }}>正在搜索产品参数和跑分...</span>
        </div>
      </div>
    </div>
  );
}
