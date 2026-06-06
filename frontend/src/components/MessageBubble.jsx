import ReactMarkdown from "react-markdown";
import { Sparkles, User } from "lucide-react";

export default function MessageBubble({ message }) {
  const isUser = message.role === "user";

  return (
    <div className="animate-fade-up" style={{ display: "flex", gap: 12, flexDirection: isUser ? "row-reverse" : "row" }}>
      {/* Avatar */}
      <div style={{
        width: 32, height: 32, borderRadius: "50%", display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0, marginTop: 2,
        background: isUser ? "linear-gradient(135deg, #059669, #10b981)" : "linear-gradient(135deg, #2563eb, #7c3aed)",
      }}>
        {isUser ? <User size={14} color="white" /> : <Sparkles size={14} color="white" />}
      </div>

      {/* Content */}
      <div style={{
        padding: isUser ? "12px 20px" : "16px 24px",
        borderRadius: isUser ? "18px 18px 4px 18px" : "18px 18px 18px 4px",
        maxWidth: isUser ? "75%" : "100%",
        background: isUser ? "var(--accent)" : "var(--bg-card)",
        color: isUser ? "white" : "var(--text)",
        border: isUser ? "none" : "1px solid var(--border)",
        boxShadow: isUser ? "none" : "var(--shadow)",
        marginLeft: isUser ? "auto" : 0,
      }}>
        {/* Product tags */}
        {message.products?.length > 0 && (
          <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginBottom: 12 }}>
            {message.products.map((p) => (
              <span key={p} className="product-tag">{p}</span>
            ))}
          </div>
        )}

        {/* Body */}
        {isUser ? (
          <p style={{ fontSize: 14, lineHeight: 1.6, margin: 0 }}>{message.content}</p>
        ) : (
          <div style={{ fontSize: 14, lineHeight: 1.6 }}>
            <MarkdownRenderer content={message.content} />
          </div>
        )}

        {/* Summary */}
        {message.summary && (
          <div style={{ marginTop: 16, paddingTop: 12, borderTop: "1px solid var(--border)", fontSize: 12.5, lineHeight: 1.6, color: "var(--text-sec)" }}>
            <span style={{ fontWeight: 500, color: "var(--text)" }}>📝 总结：</span>
            {message.summary}
          </div>
        )}
      </div>
    </div>
  );
}

function MarkdownRenderer({ content }) {
  if (!content) return null;
  return (
    <ReactMarkdown
      components={{
        table: ({ children }) => (
          <div style={{ overflow: "auto", margin: "12px 0", borderRadius: 10, border: "1px solid var(--border)" }}>
            <table className="spec-table">{children}</table>
          </div>
        ),
        thead: ({ children }) => <thead>{children}</thead>,
        tbody: ({ children }) => <tbody>{children}</tbody>,
        tr: ({ children }) => <tr>{children}</tr>,
        th: ({ children }) => <th>{children}</th>,
        td: ({ children }) => <TdCell>{children}</TdCell>,
        h3: ({ children }) => <div className="section-title">{children}</div>,
        p: ({ children }) => <p style={{ margin: "6px 0", lineHeight: 1.6 }}>{children}</p>,
        strong: ({ children }) => <strong style={{ fontWeight: 600, color: "var(--text)" }}>{children}</strong>,
        em: ({ children }) => <em style={{ color: "var(--text-sec)" }}>{children}</em>,
        ul: ({ children }) => <ul style={{ margin: "8px 0", paddingLeft: 20 }}>{children}</ul>,
        li: ({ children }) => <li style={{ fontSize: 13.5, margin: "4px 0" }}>{children}</li>,
      }}
    >
      {content}
    </ReactMarkdown>
  );
}

function TdCell({ children }) {
  const text = String(children ?? "");
  if (text.includes("未查到") || text.includes("未找到") || text.includes("未知")) {
    return <td className="val-na">{children}</td>;
  }
  const clean = text.replace(/[,，\s]/g, "").replace(/\(.*\)/, "");
  if (/^\d{3,}$/.test(clean)) {
    return <td className="val-num">{children}</td>;
  }
  if (/\d+\s*(GB|MB|MP|Hz|mAh|mm|inch|英寸)/i.test(text)) {
    return <td className="val-good">{children}</td>;
  }
  return <td>{children}</td>;
}
