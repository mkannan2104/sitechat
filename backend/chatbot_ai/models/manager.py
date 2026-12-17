"""Model download / listing / status. Models live in data/models/<org>--<name>."""
from __future__ import annotations
import shutil
from pathlib import Path
from huggingface_hub import snapshot_download
from ..config import settings

# role -> (repo, allow_patterns). Only the weights we need; skips pytorch_model.bin / onnx duplicates.
def registry() -> dict[str, dict]:
    return {
        "llm": {"repo": settings.llm_repo, "required": True, "runtime": "mlx",
                "patterns": None},
        "embedding": {"repo": settings.embed_repo, "required": True, "runtime": "torch/mps",
                      "patterns": ["*.json", "*.txt", "model.safetensors", "1_Pooling/*"]},
        "reranker": {"repo": settings.rerank_repo, "required": False, "runtime": "torch/mps",
                     "patterns": ["*.json", "*.model", "model.safetensors"]},
    }

def local_path(repo: str) -> Path:
    return settings.models_dir / repo.replace("/", "--")

def is_downloaded(repo: str) -> bool:
    p = local_path(repo)
    return p.exists() and any(p.glob("*.safetensors")) and (p / "config.json").exists()

def size_bytes(p: Path) -> int:
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) if p.exists() else 0

def download(role: str | None = None, include_optional: bool = True, progress=print) -> list[str]:
    done = []
    for name, spec in registry().items():
        if role and name != role:
            continue
        if not spec["required"] and not include_optional and role != name:
            continue
        dest = local_path(spec["repo"])
        if is_downloaded(spec["repo"]):
            progress(f"[skip] {name}: already at {dest}")
            continue
        progress(f"[download] {name}: {spec['repo']}")
        snapshot_download(spec["repo"], local_dir=str(dest), allow_patterns=spec["patterns"])
        if not is_downloaded(spec["repo"]):
            raise RuntimeError(f"download of {spec['repo']} finished but files look incomplete")
        done.append(name)
    return done

def list_models() -> list[dict]:
    out = []
    for name, spec in registry().items():
        p = local_path(spec["repo"])
        out.append({"role": name, "repo": spec["repo"], "runtime": spec["runtime"],
                    "downloaded": is_downloaded(spec["repo"]), "required": spec["required"],
                    "path": str(p), "size_mb": round(size_bytes(p) / 1e6, 1)})
    return out

def remove(role: str) -> None:
    spec = registry()[role]
    shutil.rmtree(local_path(spec["repo"]), ignore_errors=True)
