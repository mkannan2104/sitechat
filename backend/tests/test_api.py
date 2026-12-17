"""HTTP API contract tests against the live API server (auth, scoping, chat, SSE, OpenAI shape, background jobs)."""
import json, time
import httpx, pytest
from chatbot_ai.api.auth import create_key
from chatbot_ai.config import settings

pytestmark = pytest.mark.integration
BASE = f"http://{settings.api_host}:{settings.api_port}"
ADMIN = {"Authorization": f"Bearer {settings.api_keys.split(',')[0]}"}


@pytest.fixture(scope="module")
def api(kb):
    return httpx.Client(base_url=BASE, timeout=120)


@pytest.fixture(scope="module")
def solar_key(kb):
    return {"Authorization": f"Bearer {create_key('pytest-solar-key', [kb['solar']])}"}


def test_health_is_public_and_reports_dependencies(api):
    r = api.get("/health")
    assert r.status_code == 200 and r.json()["llm_endpoint"] and r.json()["qdrant"]


def test_auth_required_everywhere_else(api, kb):
    for method, path in (("GET", "/models"), ("GET", "/chatbots"), ("GET", "/status"), ("POST", "/chat"), ("POST", "/crawl")):
        assert api.request(method, path, json={}).status_code == 401, path
    assert api.get("/models", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert api.get("/models", headers={"X-API-Key": ADMIN["Authorization"][7:]}).status_code == 200      # X-API-Key header also accepted


def test_models_endpoint(api):
    d = api.get("/models", headers=ADMIN).json()
    assert d["data"][0]["id"] == settings.llm_model_name and any(m["role"] == "llm" and m["downloaded"] for m in d["local_models"])


def test_chat_returns_grounded_answer_with_sources(api, kb):
    r = api.post("/chat", headers=ADMIN, json={"tenant_id": kb["solar"], "message": "How much does the Panel X400 cost?"})
    d = r.json()
    assert r.status_code == 200 and "$240" in d["answer"] and d["grounded"] and d["sources"][0]["url"].endswith("panel-x400.html")


def test_unknown_chatbot_and_bad_input(api, kb):
    assert api.post("/chat", headers=ADMIN, json={"tenant_id": kb["solar"], "chatbot_id": "nope", "message": "hi"}).status_code == 404
    assert api.post("/chat", headers=ADMIN, json={"tenant_id": "../etc", "message": "hi"}).status_code == 422       # id pattern blocks path tricks
    assert api.post("/chat", headers=ADMIN, json={"tenant_id": kb["solar"], "message": ""}).status_code == 422
    assert api.post("/chat/stream", headers=ADMIN, json={"tenant_id": kb["solar"], "chatbot_id": "nope", "message": "x"}).status_code == 404


def test_scoped_key_cannot_cross_tenants(api, kb, solar_key):
    ok = api.post("/chat", headers=solar_key, json={"tenant_id": kb["solar"], "message": "Who is the CEO?"})
    assert ok.status_code == 200 and "Priya" in ok.json()["answer"]
    for path, body in (("/chat", {"tenant_id": kb["dental"], "message": "hours?"}),
                       ("/chat/stream", {"tenant_id": kb["dental"], "message": "hours?"}),
                       ("/knowledge/index", {"tenant_id": kb["dental"]}), ("/knowledge/process", {"tenant_id": kb["dental"]}),
                       ("/crawl", {"tenant_id": kb["dental"], "url": "http://127.0.0.1:5204"}),
                       ("/chatbots", {"tenant_id": kb["dental"], "company_name": "x"})):
        assert api.post(path, headers=solar_key, json=body).status_code == 403, path
    assert api.get("/chatbots", headers=solar_key, params={"tenant_id": kb["dental"]}).status_code == 403
    assert api.post("/v1/chat/completions", headers=solar_key, json={"model": f"{kb['dental']}/default", "messages": [{"role": "user", "content": "hi"}]}).status_code == 403
    assert {c["tenant_id"] for c in api.get("/chatbots", headers=solar_key, params={"tenant_id": kb["solar"]}).json()["chatbots"]} == {kb["solar"]}


def test_sse_stream_contract(api, kb):
    events, t0, first = [], time.perf_counter(), None
    with api.stream("POST", "/chat/stream", headers=ADMIN, json={"tenant_id": kb["dental"], "message": "How much is teeth whitening?"}) as r:
        assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
        for line in r.iter_lines():
            if line.startswith("data: "):
                payload = line[6:]
                if payload == "[DONE]":
                    events.append("[DONE]"); break
                events.append(json.loads(payload))
                if first is None and events[-1]["type"] == "token":
                    first = time.perf_counter() - t0
    assert events[-1] == "[DONE]" and events[-2]["type"] == "done"
    tokens = [e for e in events if isinstance(e, dict) and e["type"] == "token"]
    assert len(tokens) > 3 and "$350" in events[-2]["answer"] and "$350" in "".join(t["text"] for t in tokens)
    assert first < (time.perf_counter() - t0)


def test_openai_compatible_endpoint_nonstream_and_stream(api, kb):
    body = {"model": f"{kb['dental']}/default", "messages": [{"role": "user", "content": "Who are the dentists?"}]}
    d = api.post("/v1/chat/completions", headers=ADMIN, json=body).json()
    assert d["object"] == "chat.completion" and "Park" in d["choices"][0]["message"]["content"] and d["sources"]
    chunks = []
    with api.stream("POST", "/v1/chat/completions", headers=ADMIN, json={**body, "stream": True}) as r:
        for line in r.iter_lines():
            if line.startswith("data: ") and line[6:] != "[DONE]":
                chunks.append(json.loads(line[6:]))
    text = "".join(c["choices"][0]["delta"].get("content", "") for c in chunks)
    assert chunks[0]["object"] == "chat.completion.chunk" and "Park" in text and chunks[-1]["choices"][0]["finish_reason"] == "stop"
    assert api.post("/v1/chat/completions", headers=ADMIN, json={"model": "bad model!", "messages": body["messages"]}).status_code == 400


def test_chatbot_create_list_conflict(api, kb):
    cfg = {"tenant_id": kb["solar"], "chatbot_id": "api-made", "company_name": "Brightwave Solar", "industry": "manufacturing", "personality": "concise"}
    assert api.post("/chatbots", headers=ADMIN, json=cfg).status_code == 201
    assert api.post("/chatbots", headers=ADMIN, json=cfg).status_code == 409
    assert api.post("/chatbots", headers=ADMIN, params={"overwrite": True}, json=cfg).status_code == 201
    assert api.post("/chatbots", headers=ADMIN, json={**cfg, "industry": "astrology"}).status_code == 422
    assert "api-made" in [c["chatbot_id"] for c in api.get("/chatbots", headers=ADMIN, params={"tenant_id": kb["solar"]}).json()["chatbots"]]


def _wait(api, job_id, timeout=240):
    t = time.time()
    while time.time() - t < timeout:
        j = api.get(f"/jobs/{job_id}", headers=ADMIN).json()
        if j["status"] in ("completed", "failed"):
            return j
        time.sleep(1)
    raise TimeoutError(job_id)


def test_background_crawl_process_index_then_chat(api, sites, tenant_name):
    """Whole pipeline through the API as async jobs, on a brand-new tenant."""
    r = api.post("/crawl", headers=ADMIN, json={"tenant_id": tenant_name, "url": sites["php"], "max_pages": 10, "delay": 0, "use_browser": False})
    assert r.status_code == 202
    j = _wait(api, r.json()["job_id"])
    assert j["status"] == "completed" and j["result"]["successful_pages"] == 5, j
    assert api.get(f"/crawl/status/{r.json()['job_id']}", headers=ADMIN).json()["kind"] == "crawl"
    assert _wait(api, api.post("/knowledge/process", headers=ADMIN, json={"tenant_id": tenant_name}).json()["job_id"])["status"] == "completed"
    j = _wait(api, api.post("/knowledge/index", headers=ADMIN, json={"tenant_id": tenant_name}).json()["job_id"])
    assert j["status"] == "completed" and j["result"]["chunks"] >= 5
    api.post("/chatbots", headers=ADMIN, json={"tenant_id": tenant_name, "company_name": "Cedar Valley Dental", "industry": "healthcare"})
    assert "$350" in api.post("/chat", headers=ADMIN, json={"tenant_id": tenant_name, "message": "price of teeth whitening?"}).json()["answer"]
    assert api.get("/jobs/does-not-exist", headers=ADMIN).status_code == 404
    assert api.get("/jobs/..%2F..%2Fetc", headers=ADMIN).status_code in (404, 422)


def test_crawl_request_validation(api):
    assert api.post("/crawl", headers=ADMIN, json={"tenant_id": "x", "url": "ftp://bad"}).status_code == 422
    assert api.post("/crawl", headers=ADMIN, json={"tenant_id": "x", "url": "http://a.com", "max_pages": 10**6}).status_code == 422


def test_concurrent_http_chats_from_both_tenants(api, kb):
    import concurrent.futures as cf
    jobs = [(kb["solar"], "How much does the Panel X400 cost?", "$240"), (kb["dental"], "How much is teeth whitening?", "$350")] * 4
    def call(j):
        return httpx.post(f"{BASE}/chat", headers=ADMIN, timeout=180, json={"tenant_id": j[0], "message": j[1] + " "}).json()["answer"]
    with cf.ThreadPoolExecutor(8) as ex:
        outs = list(ex.map(call, jobs))
    for (t, q, want), out in zip(jobs, outs):
        assert want in out, (q, out)
