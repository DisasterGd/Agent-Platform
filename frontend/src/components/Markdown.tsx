import { memo, useDeferredValue, useEffect, useMemo, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import type { Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";
import katex from "katex";
import "katex/dist/katex.min.css";
import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { oneLight } from "react-syntax-highlighter/dist/esm/styles/prism";

let mermaidSeq = 0;

/** 把 LaTeX 标准定界符 \(...\) / \[...\] 归一化为 remark-math 认识的 $...$ / $$...$$。
 *  必须在 remark-math 解析前对原始文本做，否则转换后的 $ 不会被重新解析。 */
function normalizeLatex(content: string): string {
  return content
    .replace(/\\\[([\s\S]*?)\\\]/g, (_m: string, x: string) => `$$\n${x}\n$$`)
    .replace(/\\\(([\s\S]*?)\\\)/g, (_m: string, x: string) => `$${x}$`);
}

/** 段落级奇数 $ 保护：旧数据里失配的定界符会让 $ 跨句错位配对，把整段中文吞进一个数学节点，
 *  KaTeX 随即整段标红（ParseError: Can't use function '$' in math mode）。
 *  若某个以空行分隔的块内未转义 $ 的数量为奇数，则定界符必然失配——把段内 $ 全部转义为字面量，
 *  宁可退化为显示原始文本，也不让公式错误污染整段。围栏代码块不参与配对，须原样保留。 */
function guardUnbalancedDollars(content: string): string {
  const guardParagraphs = (text: string): string =>
    text
      .split(/\n{2,}/)
      .map(block => {
        let count = 0;
        for (let i = 0; i < block.length; i++) {
          if (block[i] === "$" && block[i - 1] !== "\\") count += 1;
        }
        return count % 2 === 1 ? block.replace(/(?<!\\)\$/g, "\\$") : block;
      })
      .join("\n\n");
  // 以 ``` 围栏切分：奇数段是代码块，原样保留（代码里的 $ 不参与公式配对）
  return content.split(/(```[\s\S]*?(?:```|$))/g).map((part, i) => (i % 2 === 1 ? part : guardParagraphs(part))).join("");
}

/** v0.9.2 反“整段包围栏”：模型偶尔把本该直接渲染的 Markdown 回答整体包进一层 ```（或 ````）
 *  围栏（信息串为空或 text），用户看到的就是一大块未渲染的源码。当整条消息恰为单个外围栏、
 *  且围栏内容本身像 Markdown 文档（内含围栏代码块 / 标题 / 表格）时，剥掉外层围栏按正常 Markdown 渲染。
 *  仅在整条消息匹配时生效：带前置说明的正文、真正的纯代码回答（无语言围栏且不含嵌套围栏）不会被误伤。 */
function unwrapRedundantFence(content: string): string {
  const m = /^(`{3,})[ \t]*(?:text)?[ \t]*\r?\n([\s\S]*?)(?:\r?\n\1`*[ \t]*)?$/.exec(content.trim());
  if (!m) return content;
  const inner = m[2];
  const looksLikeMarkdown =
    /(^|\n)[ \t]*```/.test(inner) ||
    /(^|\n)#{1,6}[ \t]\S/.test(inner) ||
    /(^|\n)[ \t]*\|.*\|/.test(inner);
  return looksLikeMarkdown ? inner : content;
}

/** 代码块：带语言标签 + 复制按钮，流式输出时用 useDeferredValue 让高亮“追赶”而非阻塞。
 *  v0.9.2 水平滚动条 sticky 常驻可视底部（.codeblock-hbar）——实测 react-syntax-highlighter 的
 *  wrapLongLines 被 codeTagProps 默认 whiteSpace:pre 覆盖（v15.6 已知行为），长行从不折行，
 *  真正横向滚动的是它内部的 <pre>（原生横滚条贴在块内容最底部，必须竖向滚到底才能用）。
 *  因此：量 <pre> 的 scrollWidth、同步 <pre> 的 scrollLeft，并隐藏 <pre> 原生横滚条，
 *  由 sticky 条统一接管——块内任意位置都能左右操控。 */
const CodeBlock = memo(function CodeBlock({ language, code }: { language: string; code: string }) {
  const deferredCode = useDeferredValue(code);
  const [copied, setCopied] = useState(false);
  const bodyRef = useRef<HTMLDivElement>(null);
  const barRef = useRef<HTMLDivElement>(null);
  const preRef = useRef<HTMLPreElement>(null);
  // v0.9.7 回声抑制：双向同步（pre.scrollLeft ↔ bar.scrollLeft）不再裸写。
  // 之前拖拽抖动的根因：拖 bar → onScroll 写 pre → pre 的 scroll 事件又写回 bar，
  // 而浏览器正按指针位置拖动原生滑块，程序化写回会移动滑块，下一帧拖拽增量
  // 相对新位置计算 → 来回打架。现改为「写入方置回声标志，回声事件消费掉即忽略」，
  // 拖拽期间 bar 永不被程序写回；仅当值真的变化才写（否则无事件、标志会悬空误吞）。
  const preEchoRef = useRef(false);
  const barEchoRef = useRef(false);
  const [hbarWidth, setHbarWidth] = useState(0);

  const setScroll = (el: HTMLElement, value: number, echo: React.MutableRefObject<boolean>) => {
    if (Math.abs(el.scrollLeft - value) > 0.5) {
      echo.current = true;
      el.scrollLeft = value;
    }
  };

  useEffect(() => {
    const body = bodyRef.current;
    const pre = body?.querySelector("pre");
    if (!body || !pre) return;
    preRef.current = pre;
    const measure = () => {
      if (pre.scrollWidth - pre.clientWidth > 1) {
        setHbarWidth(pre.scrollWidth);
        const bar = barRef.current;
        if (bar) setScroll(bar, pre.scrollLeft, barEchoRef);
      } else {
        setHbarWidth(0);
      }
    };
    measure();
    const onPreScroll = () => {
      if (preEchoRef.current) {
        preEchoRef.current = false; // bar→pre 写入的回声，吞掉
        return;
      }
      const bar = barRef.current;
      if (bar) setScroll(bar, pre.scrollLeft, barEchoRef);
    };
    pre.addEventListener("scroll", onPreScroll);
    const ro = new ResizeObserver(measure);
    ro.observe(body);
    ro.observe(pre);
    window.addEventListener("resize", measure);
    return () => {
      pre.removeEventListener("scroll", onPreScroll);
      ro.disconnect();
      window.removeEventListener("resize", measure);
    };
  }, [deferredCode]);

  async function copy() {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      /* 剪贴板不可用则忽略 */
    }
  }

  return (
    <div className="codeblock">
      <div className="codeblock-head">
        <span>{language || "text"}</span>
        <button type="button" onClick={() => void copy()}>{copied ? "已复制" : "复制"}</button>
      </div>
      {/* v0.8.2 固定区域：超长代码块在框内滚动，不再把整条对话流撑到没边 */}
      <div className="codeblock-body" ref={bodyRef}>
        <SyntaxHighlighter
          language={language || "text"}
          style={oneLight}
          wrapLongLines
          customStyle={{ margin: 0, background: "transparent", fontSize: "13px", lineHeight: "1.6", fontFamily: '"IBM Plex Mono","SFMono-Regular",Consolas,monospace' }}
        >
          {deferredCode}
        </SyntaxHighlighter>
        {hbarWidth > 0 && (
          <div
            className="codeblock-hbar"
            ref={barRef}
            onScroll={(e) => {
              if (barEchoRef.current) {
                barEchoRef.current = false; // pre→bar 写入的回声，吞掉
                return;
              }
              const pre = preRef.current;
              if (pre) setScroll(pre, e.currentTarget.scrollLeft, preEchoRef);
            }}
          >
            <div style={{ width: hbarWidth, height: 1 }} />
          </div>
        )}
      </div>
    </div>
  );
});

/** 独立公式块（```math 代码块）用 KaTeX 渲染成显示公式（兜底，通常由 rehype-katex 处理）。 */
const KatexBlock = memo(function KatexBlock({ tex }: { tex: string }) {
  const html = useMemo(() => {
    try {
      return katex.renderToString(tex, { displayMode: true, throwOnError: false });
    } catch {
      return "";
    }
  }, [tex]);
  if (!html) {
    return <pre className="mermaid-fallback"><code>{tex}</code></pre>;
  }
  return <div className="katex-block" dangerouslySetInnerHTML={{ __html: html }} />;
});

/** Mermaid 流程图：流式期间未闭合/解析失败时回退为源码，闭合后再渲染成图。 */
const Mermaid = memo(function Mermaid({ code }: { code: string }) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    const id = `mmd-${++mermaidSeq}`;
    const timer = window.setTimeout(async () => {
      try {
        const { default: mermaid } = await import("mermaid");
        if (cancelled) return;
        mermaid.initialize({ startOnLoad: false, theme: "neutral", securityLevel: "strict" });
        const { svg } = await mermaid.render(id, code);
        if (cancelled) return;
        if (containerRef.current) containerRef.current.innerHTML = svg;
        setFailed(false);
      } catch {
        if (!cancelled) {
          if (containerRef.current) containerRef.current.innerHTML = "";
          setFailed(true);
        }
      }
    }, 300);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [code]);

  return (
    <div className="mermaid-wrap">
      {failed && (
        <div className="mermaid-fallback">
          <span>Mermaid 图表源码</span>
          <pre><code>{code}</code></pre>
        </div>
      )}
      <div className="mermaid" ref={containerRef} />
    </div>
  );
});

const components: Components = {
  // 代码块外层 <pre> 仅透传子节点，让 CodeBlock 的 div 成为真正的块元素。
  pre({ children }) {
    return <>{children}</>;
  },
  code({ className, children }) {
    const match = /language-([\w+-]+)/.exec(className || "");
    const raw = String(children).replace(/\n$/, "");
    const isBlock = Boolean(match) || raw.includes("\n");
    if (!isBlock) {
      return <code className="md-inline-code">{children}</code>;
    }
    const lang = match ? match[1].toLowerCase() : "";
    if (lang === "mermaid") return <Mermaid code={raw} />;
    if (lang === "math" || lang === "latex" || lang === "tex") return <KatexBlock tex={raw} />;
    return <CodeBlock language={lang} code={raw} />;
  },
};

export default memo(function Markdown({ content }: { content: string }) {
  return (
    <div className="markdown">
      <ReactMarkdown
        remarkPlugins={[remarkGfm, remarkMath]}
        rehypePlugins={[[rehypeKatex, { throwOnError: false, errorColor: "#cc0000", strict: false }]]}
        components={components}
      >
        {guardUnbalancedDollars(normalizeLatex(unwrapRedundantFence(content)))}
      </ReactMarkdown>
    </div>
  );
});
