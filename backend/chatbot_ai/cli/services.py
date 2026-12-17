"""Start/stop/inspect the three runtime services: Qdrant (docker), MLX inference server, API server."""
from __future__ import annotations
import os, shutil, signal, subprocess, sys, time
from pathlib import Path
from urllib.parse import urlparse
import httpx
from ..config import ROOT, settings


def _pidfile(name: str) -> Path:
    return settings.run_dir / f"{name}.pid"


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def pid_of(name: str) -> int | None:
    p = _pidfile(name)
    if p.exists():
        try:
            pid = int(p.read_text())
            if _alive(pid):
                return pid
        except ValueError:
            pass
        p.unlink(missing_ok=True)
    return None


def _http_ok(url: str, headers: dict | None = None, timeout: float = 2.0) -> bool:
    try:
        return httpx.get(url, headers=headers, timeout=timeout).status_code < 500
    except Exception:
        return False


def inference_health_url() -> str:
    return settings.llm_base_url.rstrip("/").removesuffix("/v1") + "/health"


def inference_ok() -> bool:
    r = None
    try:
        r = httpx.get(inference_health_url(), timeout=2)
        if r.status_code == 200 and r.json().get("status") in ("ok", None):
            return True
    except Exception:
        pass
    return _http_ok(settings.llm_base_url.rstrip("/") + "/models", {"Authorization": f"Bearer {settings.llm_api_key}"})


def api_ok() -> bool:
    return _http_ok(f"http://{settings.api_host}:{settings.api_port}/health")


def qdrant_ok() -> bool:
    return _http_ok(settings.qdrant_url.rstrip("/") + "/readyz")


def docker_available() -> bool:
    if not shutil.which("docker"):
        return False
    return subprocess.run(["docker", "info"], capture_output=True).returncode == 0


def start_qdrant() -> str:
    if qdrant_ok():
        return "already running"
    if not docker_available():
        raise RuntimeError("Qdrant is not reachable and Docker is not available. Start Qdrant, or set CHATBOT_AI_QDRANT_PATH for embedded mode.")
    name = settings.qdrant_container
    exists = subprocess.run(["docker", "inspect", name], capture_output=True).returncode == 0
    if exists:
        subprocess.run(["docker", "start", name], check=True, capture_output=True)
    else:
        storage = settings.data_dir / "qdrant"
        storage.mkdir(parents=True, exist_ok=True)
        port = urlparse(settings.qdrant_url).port or 6333
        subprocess.run(["docker", "run", "-d", "--name", name, "--restart", "unless-stopped", "-p", f"127.0.0.1:{port}:6333",
                        "-v", f"{storage}:/qdrant/storage", "qdrant/qdrant:latest"], check=True, capture_output=True)
    for _ in range(40):
        if qdrant_ok():
            return "started"
        time.sleep(0.5)
    raise RuntimeError("Qdrant container did not become ready")


def stop_qdrant() -> str:
    if subprocess.run(["docker", "inspect", settings.qdrant_container], capture_output=True).returncode != 0:
        return "not present"
    subprocess.run(["docker", "stop", settings.qdrant_container], capture_output=True)
    return "stopped"


def _spawn(name: str, module: str, wait_fn, timeout: float) -> str:
    if wait_fn():
        return "already running" + (f" (pid {pid_of(name)})" if pid_of(name) else " (external)")
    log = open(settings.log_dir / f"{name}.out", "ab")
    proc = subprocess.Popen([sys.executable, "-m", module], cwd=str(ROOT), stdout=log, stderr=log,
                            start_new_session=True, env={**os.environ})
    _pidfile(name).write_text(str(proc.pid))
    t0 = time.time()
    while time.time() - t0 < timeout:
        if proc.poll() is not None:
            raise RuntimeError(f"{name} exited with code {proc.returncode}; see logs/{name}.out")
        if wait_fn():
            return f"started (pid {proc.pid}, {time.time() - t0:.1f}s)"
        time.sleep(0.5)
    raise RuntimeError(f"{name} did not become healthy in {timeout:.0f}s; see logs/{name}.out")


def start_inference() -> str:
    if "127.0.0.1" not in settings.llm_base_url and "localhost" not in settings.llm_base_url:
        return f"external endpoint configured ({settings.llm_base_url}); nothing to start"
    return _spawn("inference", "chatbot_ai.inference.mlx_server", inference_ok, 120)


def start_api() -> str:
    return _spawn("api", "chatbot_ai.api.app", api_ok, 90)


def worker_ok() -> bool:
    """The worker touches a heartbeat file every loop; healthy if it did so recently and its pid is alive."""
    hb = settings.run_dir / "worker.heartbeat"
    return bool(pid_of("worker")) and hb.exists() and time.time() - hb.stat().st_mtime < 30


def start_worker() -> str:
    return _spawn("worker", "chatbot_ai.platform.worker", worker_ok, 60)


MAILPIT = "chatbot-ai-mailpit"


def mailpit_wanted() -> bool:
    return settings.smtp_host in ("127.0.0.1", "localhost") and settings.smtp_port == 1025


def start_mailpit() -> str:
    """Local SMTP catcher (only when SMTP points at localhost:1025). Real SMTP is configured in .env."""
    if not mailpit_wanted():
        return f"external SMTP configured ({settings.smtp_host}:{settings.smtp_port}); nothing to start"
    if not docker_available():
        return "docker not available - emails will fail until SMTP is configured"
    r = subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", MAILPIT], capture_output=True, text=True)
    if r.returncode == 0 and r.stdout.strip() == "true":
        return "already running (inbox: http://127.0.0.1:8025)"
    if r.returncode == 0:
        subprocess.run(["docker", "start", MAILPIT], capture_output=True, check=True)
    else:
        subprocess.run(["docker", "run", "-d", "--name", MAILPIT, "-p", "127.0.0.1:1025:1025", "-p", "127.0.0.1:8025:8025",
                        "--restart", "unless-stopped", "axllent/mailpit:latest"], capture_output=True, check=True)
    return "started (inbox: http://127.0.0.1:8025)"


def stop(name: str) -> str:
    pid = pid_of(name)
    if not pid:
        return "not running (no pid file)"
    os.kill(pid, signal.SIGTERM)
    for _ in range(40):
        if not _alive(pid):
            break
        time.sleep(0.25)
    else:
        os.kill(pid, signal.SIGKILL)
    _pidfile(name).unlink(missing_ok=True)
    return f"stopped (pid {pid})"
