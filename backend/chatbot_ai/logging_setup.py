import logging, logging.handlers
from .config import settings

def setup_logging(name: str = "chatbot_ai", level: int = logging.INFO) -> logging.Logger:
    root = logging.getLogger()
    if getattr(root, "_chatbot_ai_configured", False):
        return logging.getLogger(name)
    root.setLevel(level)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    fh = logging.handlers.RotatingFileHandler(settings.log_dir / f"{name}.log", maxBytes=5_000_000, backupCount=3)
    fh.setFormatter(fmt); root.addHandler(fh)
    sh = logging.StreamHandler(); sh.setFormatter(fmt); root.addHandler(sh)
    for noisy in ("httpx", "httpcore", "urllib3", "sentence_transformers"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    root._chatbot_ai_configured = True  # type: ignore[attr-defined]
    return logging.getLogger(name)
