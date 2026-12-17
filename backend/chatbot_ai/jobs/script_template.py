"""Generates the copy-paste JavaScript connector shown in the UI."""
from __future__ import annotations
import json


def build_script(company: str, base_url: str, tenant_id: str, api_key: str) -> str:
    endpoint = f"{base_url}/bot/{tenant_id}"
    return f'''/**
 * {company} knowledge chatbot - connector for AI agents.
 * Works in Node 18+, Bun, Deno and browsers (uses the standard fetch API; no dependencies).
 * The API key below only grants access to THIS site's knowledge - keep it server-side where you can.
 */
const CHATBOT_BASE_URL = {json.dumps(base_url)};
const CHATBOT_TENANT_ID = {json.dumps(tenant_id)};
const CHATBOT_ENDPOINT = {json.dumps(endpoint)};
const CHATBOT_API_KEY = {json.dumps(api_key)};

const headers = {{ "Authorization": `Bearer ${{CHATBOT_API_KEY}}`, "Content-Type": "application/json" }};

/** Ask a question. Resolves to {{ answer, sources: [{{url, title}}], grounded, fallback }}.
 *  `history` is optional: [{{ role: "user" | "assistant", content: "..." }}] for follow-up questions. */
async function askChatbot(message, history = []) {{
  const res = await fetch(CHATBOT_ENDPOINT, {{ method: "POST", headers, body: JSON.stringify({{ message, history }}) }});
  if (!res.ok) throw new Error(`Chatbot request failed: ${{res.status}} ${{await res.text()}}`);
  return res.json();
}}

/** Streaming variant: calls onToken(text) as the answer is generated; resolves to the final result. */
async function askChatbotStream(message, onToken, history = []) {{
  const res = await fetch(`${{CHATBOT_BASE_URL}}/chat/stream`, {{
    method: "POST", headers, body: JSON.stringify({{ tenant_id: CHATBOT_TENANT_ID, message, history }}),
  }});
  if (!res.ok) throw new Error(`Chatbot request failed: ${{res.status}} ${{await res.text()}}`);
  const reader = res.body.getReader(), decoder = new TextDecoder();
  let buffer = "", final = null;
  while (true) {{
    const {{ value, done }} = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, {{ stream: true }});
    const lines = buffer.split("\\n");
    buffer = lines.pop();
    for (const line of lines) {{
      if (!line.startsWith("data: ") || line === "data: [DONE]") continue;
      const ev = JSON.parse(line.slice(6));
      if (ev.type === "token") onToken(ev.text);
      else if (ev.type === "replace") onToken("\\n" + ev.text);   // late refusal: show the fallback text
      else if (ev.type === "done") final = ev;
      else if (ev.type === "error") throw new Error(ev.message);
    }}
  }}
  return final;
}}

/** Tool definition for function-calling agents (OpenAI / Anthropic style) + its handler. */
const chatbotTool = {{
  name: "ask_{company_slug(company)}_knowledge_base",
  description: "Answer questions about {company.replace('"', "'")} using its official website content. Returns a grounded answer with source URLs, or a fallback if the site does not contain the answer.",
  parameters: {{ type: "object", properties: {{ question: {{ type: "string", description: "The user's question" }} }}, required: ["question"] }},
}};
async function chatbotToolHandler({{ question }}) {{
  const r = await askChatbot(question);
  return JSON.stringify({{ answer: r.answer, sources: (r.sources || []).map((s) => s.url) }});
}}

// Example:
// askChatbot("What services do you offer?").then((r) => console.log(r.answer, r.sources));
'''


def company_slug(name: str) -> str:
    import re
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:32] or "company"
