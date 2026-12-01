import { escapeHtml } from "./dom.js";

function renderInline(escaped) {
  let out = escaped;
  // Inline code
  out = out.replace(/`([^`\n]+)`/g, '<code class="md-inline-code">$1</code>');
  // Bold
  out = out.replace(/\*\*([^*\n]+)\*\*/g, "<strong>$1</strong>");
  // Italic
  out = out.replace(/(^|[^*])\*([^*\n]+)\*(?!\*)/g, "$1<em>$2</em>");
  return out;
}

/** Safe Markdown-to-HTML converter (escapes raw HTML before formatting) */
export function renderMarkdown(source) {
  if (!source || !source.trim()) {
    return '<p class="field-hint">Текст не добавлен.</p>';
  }

  const lines = source.replace(/\r\n/g, "\n").split("\n");
  const html = [];
  let inCodeBlock = false;
  let codeLines = [];
  let listType = null; // "ul" | "ol"

  const closeList = () => {
    if (listType) {
      html.push(`</${listType}>`);
      listType = null;
    }
  };

  for (const rawLine of lines) {
    if (rawLine.trim().startsWith("```")) {
      closeList();
      if (!inCodeBlock) {
        inCodeBlock = true;
        codeLines = [];
      } else {
        html.push(`<pre class="md-code-block"><code>${escapeHtml(codeLines.join("\n"))}</code></pre>`);
        inCodeBlock = false;
      }
      continue;
    }

    if (inCodeBlock) {
      codeLines.push(rawLine);
      continue;
    }

    const trimmed = rawLine.trim();
    if (!trimmed) {
      closeList();
      continue;
    }

    const headingMatch = trimmed.match(/^(#{1,3})\s+(.+)$/);
    if (headingMatch) {
      closeList();
      const level = Math.min(3, headingMatch[1].length) + 1; // h2..h4 inside content
      html.push(`<h${level} class="md-heading">${renderInline(escapeHtml(headingMatch[2]))}</h${level}>`);
      continue;
    }

    if (trimmed.startsWith("> ")) {
      closeList();
      html.push(`<blockquote class="md-quote">${renderInline(escapeHtml(trimmed.slice(2)))}</blockquote>`);
      continue;
    }

    const ulMatch = trimmed.match(/^[-*]\s+(.+)$/);
    if (ulMatch) {
      if (listType !== "ul") {
        closeList();
        listType = "ul";
        html.push('<ul class="md-list">');
      }
      html.push(`<li>${renderInline(escapeHtml(ulMatch[1]))}</li>`);
      continue;
    }

    const olMatch = trimmed.match(/^\d+[.)]\s+(.+)$/);
    if (olMatch) {
      if (listType !== "ol") {
        closeList();
        listType = "ol";
        html.push('<ol class="md-list">');
      }
      html.push(`<li>${renderInline(escapeHtml(olMatch[1]))}</li>`);
      continue;
    }

    closeList();
    html.push(`<p>${renderInline(escapeHtml(trimmed))}</p>`);
  }

  closeList();
  if (inCodeBlock) {
    html.push(`<pre class="md-code-block"><code>${escapeHtml(codeLines.join("\n"))}</code></pre>`);
  }

  return `<div class="md-body">${html.join("")}</div>`;
}
