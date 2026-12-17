// Safe minimal rich text: builds DOM nodes only (no innerHTML of server text).
// Supports paragraphs, line breaks, **bold**, "- "/"* " bullets, "1. " numbered lists,
// [label](https://url) links and bare http(s) URLs.

export function el<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  cls?: string,
  text?: string,
): HTMLElementTagNameMap[K] {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}

export function safeUrl(u: string): string | null {
  try {
    const p = new URL(u);
    return p.protocol === "http:" || p.protocol === "https:" ? p.href : null;
  } catch {
    return null;
  }
}

export function link(href: string, label: string): HTMLAnchorElement {
  const a = el("a", "", label);
  a.href = href;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  return a;
}

const INLINE = /\*\*([^*\n]+?)\*\*|\[([^\]\n]+)\]\((https?:\/\/[^\s)]+)\)|(https?:\/\/[^\s<>"'`]+)/g;

function inline(parent: Node, text: string): void {
  let last = 0;
  let m: RegExpExecArray | null;
  INLINE.lastIndex = 0;
  while ((m = INLINE.exec(text))) {
    if (m.index > last) parent.appendChild(document.createTextNode(text.slice(last, m.index)));
    let end = INLINE.lastIndex;
    if (m[1] != null) {
      const b = el("strong");
      inline(b, m[1]);
      parent.appendChild(b);
    } else {
      let url = m[3] || m[4];
      let label = m[2];
      if (m[4]) {
        // strip trailing punctuation / unbalanced closing paren from bare URLs
        const t = /[.,;:!?)\]*]+$/.exec(url);
        if (t) {
          url = url.slice(0, -t[0].length);
          end -= t[0].length;
        }
      }
      const href = safeUrl(url);
      if (href) parent.appendChild(link(href, label || url));
      else parent.appendChild(document.createTextNode(text.slice(m.index, end)));
    }
    last = end;
    INLINE.lastIndex = end;
  }
  if (last < text.length) parent.appendChild(document.createTextNode(text.slice(last)));
}

const BULLET = /^\s*[-*•]\s+(.*)$/;
const NUM = /^\s*(\d{1,3})[.)]\s+(.*)$/;

export function renderText(text: string): DocumentFragment {
  const frag = document.createDocumentFragment();
  const lines = (text || "").replace(/\r\n?/g, "\n").split("\n");
  let p: HTMLElement | null = null;
  let list: HTMLElement | null = null;
  let listType = "";
  for (const line of lines) {
    const b = BULLET.exec(line);
    const n = b ? null : NUM.exec(line);
    if (b || n) {
      p = null;
      const type = b ? "ul" : "ol";
      if (!list || listType !== type) {
        list = el(type as "ul");
        listType = type;
        if (n && n[1] !== "1") list.setAttribute("start", n[1]);
        frag.appendChild(list);
      }
      const li = el("li");
      inline(li, b ? b[1] : n![2]);
      list.appendChild(li);
      continue;
    }
    list = null;
    if (!line.trim()) {
      p = null;
      continue;
    }
    if (p) p.appendChild(el("br"));
    else {
      p = el("p");
      frag.appendChild(p);
    }
    inline(p, line);
  }
  return frag;
}
