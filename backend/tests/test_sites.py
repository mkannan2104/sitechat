"""One-click site -> chatbot flow: /sites job, lossless SSE progress, generated endpoint + JS script actually work."""
import json, shutil, subprocess, time
import httpx, pytest
from chatbot_ai.api.auth import _file as keys_file, create_key
from chatbot_ai.config import settings
from tests.conftest import purge_tenant

pytestmark = pytest.mark.integration
BASE = f"http://{settings.api_host}:{settings.api_port}"
ADMIN = {"Authorization": f"Bearer {settings.api_keys.split(',')[0]}"}
STAGES = ["Crawling", "Indexing", "Processing", "API Endpoint Creation", "JavaScript Script Generation"]


def sse(client, path, timeout=300):
    """Yield (event, data) pairs from an SSE endpoint."""
    with client.stream("GET", path, headers=ADMIN, timeout=timeout) as r:
        assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
        ev = None
        for line in r.iter_lines():
            if line.startswith("event: "):
                ev = line[7:]
            elif line.startswith("data: "):
                yield ev, json.loads(line[6:])
                if ev == "end":
                    return


@pytest.fixture(scope="module")
def built(sites, services):
    """Build a real chatbot from the PHP test site through the API, recording every SSE state in order."""
    tenant = "127-0-0-1-5204"
    purge_tenant(tenant)
    c = httpx.Client(base_url=BASE, timeout=60)
    r = c.post("/sites", headers=ADMIN, json={"url": sites["php"]})
    assert r.status_code == 202, r.text
    job = r.json()
    states = [d for ev, d in sse(c, job["events_url"]) if ev == "state"]
    yield {"job": job, "states": states, "final": states[-1], "tenant": tenant, "client": c}
    purge_tenant(tenant)
    kf = keys_file()
    if kf.exists():                                              # remove the key this test created
        data = {h: v for h, v in json.loads(kf.read_text()).items() if v["name"] != f"site-{tenant}"}
        kf.write_text(json.dumps(data, indent=1))


def test_stages_progress_in_order_with_real_details(built):
    final = built["final"]
    assert final["status"] == "completed" and final["error"] is None
    assert [s["title"] for s in final["stages"]] == STAGES and all(s["status"] == "done" for s in final["stages"])
    running_order = []
    for st in built["states"]:                                   # every stage was observed 'running' - none skipped by sampling
        for s in st["stages"]:
            if s["status"] == "running" and (not running_order or running_order[-1] != s["title"]):
                running_order.append(s["title"])
    assert running_order == STAGES, running_order
    details = [s["detail"] for st in built["states"] for s in st["stages"] if s["status"] == "running"]
    assert any("crawled" in d for d in details) and any("Structuring page" in d for d in details)
    # statuses never go backwards (pending -> running -> done)
    rank = {"pending": 0, "running": 1, "done": 2, "error": 2}
    prev = [0] * 5
    for st in built["states"]:
        cur = [rank[s["status"]] for s in st["stages"]]
        assert all(c >= p for c, p in zip(cur, prev)), st["stages"]
        prev = cur


def test_result_has_endpoint_key_and_script(built):
    r = built["final"]["result"]
    assert r["endpoint"] == f"{settings.api_public_url}/bot/{built['tenant']}" and r["api_key"].startswith("cai_")
    assert r["endpoint"] in r["script"] and r["api_key"] in r["script"] and "askChatbot" in r["script"]
    assert r["pages"] == 5 and r["chunks"] >= 5 and r["company"]


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_generated_script_is_valid_javascript_and_runs(built, tmp_path):
    r = built["final"]["result"]
    f = tmp_path / "agent.js"
    f.write_text(r["script"] + '\naskChatbot("How much is teeth whitening?").then(r => { console.log(JSON.stringify(r)); });\n')
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    ans = json.loads(out.stdout.strip().splitlines()[-1])
    assert "$350" in ans["answer"] and ans["grounded"] and ans["sources"]


def test_endpoint_works_with_returned_key_and_is_tenant_scoped(built):
    r, c = built["final"]["result"], httpx.Client(timeout=120)
    ok = c.post(r["endpoint"], headers={"Authorization": f"Bearer {r['api_key']}"}, json={"message": "Who are the dentists?"})
    assert ok.status_code == 200 and "Park" in ok.json()["answer"]
    other = c.post(f"{BASE}/bot/pytest-nonexistent", headers={"Authorization": f"Bearer {r['api_key']}"}, json={"message": "hi"})
    assert other.status_code == 403                                  # the generated key cannot reach any other tenant
    assert c.post(r["endpoint"], json={"message": "hi"}).status_code == 401
    assert c.post(f"{BASE}/chat", headers={"Authorization": f"Bearer {r['api_key']}"},
                  json={"tenant_id": "pytest-solar", "message": "hi"}).status_code == 403


def test_reconnect_receives_current_state(built):
    """EventSource reconnects on its own; a late connection must get the full final state immediately."""
    evs = list(sse(built["client"], f"/sites/{built['job']['job_id']}/events"))
    assert evs[-1][0] == "end" and evs[-2][1]["status"] == "completed" and evs[-2][1]["result"]["endpoint"]


def test_validation_and_authorization(built):
    c = built["client"]
    assert c.post("/sites", headers=ADMIN, json={"url": "not a url"}).status_code == 422
    assert c.post("/sites", headers=ADMIN, json={"url": "ftp://x.com"}).status_code == 422
    assert c.post("/sites", json={"url": "http://x.com"}).status_code == 401
    scoped = {"Authorization": f"Bearer {create_key('pytest-scoped', ['pytest-solar'])}"}
    try:
        assert c.post("/sites", headers=scoped, json={"url": "http://x.com"}).status_code == 403   # only admins can create sites
        assert c.get(f"/sites/{built['job']['job_id']}", headers=scoped).status_code == 403          # nor read other tenants' builds
    finally:
        kf = keys_file(); kf.write_text(json.dumps({h: v for h, v in json.loads(kf.read_text()).items() if v["name"] != "pytest-scoped"}))
    assert c.get("/sites/doesnotexist1", headers=ADMIN).status_code == 404


def test_failure_is_reported_on_the_failing_stage(services):
    c = httpx.Client(base_url=BASE, timeout=60)
    job = c.post("/sites", headers=ADMIN, json={"url": "http://127.0.0.1:59998"}).json()
    try:
        states = [d for ev, d in sse(c, job["events_url"]) if ev == "state"]
        final = states[-1]
        assert final["status"] == "failed" and final["result"] is None
        assert final["stages"][0]["status"] == "error" and "Could not read any content" in final["stages"][0]["detail"]
        assert all(s["status"] == "pending" for s in final["stages"][1:])
    finally:
        purge_tenant(job["tenant_id"])


def test_duplicate_submission_joins_the_running_build(services):
    c = httpx.Client(base_url=BASE, timeout=60)
    a = c.post("/sites", headers=ADMIN, json={"url": "http://127.0.0.1:59997"}).json()
    b = c.post("/sites", headers=ADMIN, json={"url": "http://127.0.0.1:59997"}).json()
    try:
        assert b["job_id"] == a["job_id"] and b.get("already_running")
    finally:
        list(sse(c, a["events_url"])); purge_tenant(a["tenant_id"])


def test_cors_allows_browser_agents(services):
    r = httpx.options(f"{BASE}/bot/x", headers={"Origin": "https://agent.example", "Access-Control-Request-Method": "POST",
                                                  "Access-Control-Request-Headers": "authorization,content-type"})
    assert r.status_code == 200 and r.headers["access-control-allow-origin"] in ("*", "https://agent.example")
