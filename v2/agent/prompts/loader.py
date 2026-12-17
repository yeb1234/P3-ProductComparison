"""提示词加载器：registry.yaml + v1/ 目录，带 sha256 漂移校验。"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import yaml

BASE_DIR = Path(__file__).resolve().parent


@dataclass(frozen=True)
class PromptAsset:
    key: str
    version: str
    path: str
    text: str
    sha256: str
    model: str = ""


class PromptRegistry:
    def __init__(self, base_dir: Path | None = None):
        self.base = base_dir or BASE_DIR
        self.registry = yaml.safe_load((self.base / "registry.yaml").read_text(encoding="utf-8")) or {}
        self.defaults = self.registry.get("defaults", {}) or {}
        self.entries = self.registry.get("prompts", {}) or {}

    def versions(self) -> dict[str, str]:
        return {k: str(v) for k, v in self.defaults.items()}

    def load(self, key: str, version: str | None = None) -> PromptAsset:
        if key not in self.entries:
            raise KeyError(f"提示词 {key} 未注册")
        ver = version or str(self.defaults.get(key, "v1"))
        entry = self.entries[key].get(ver)
        if not entry:
            raise KeyError(f"提示词 {key} 没有版本 {ver}")
        path = self.base / entry["file"]
        text = path.read_text(encoding="utf-8")
        sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
        expected = (entry.get("sha256") or "").strip()
        if expected and expected != sha:
            raise ValueError(f"提示词 {key}@{ver} 内容与 registry 记录的 sha256 不一致，疑似被手改")
        return PromptAsset(key=key, version=ver, path=str(path), text=text,
                           sha256=sha, model=str(entry.get("model", "")))


_registry: PromptRegistry | None = None


def registry() -> PromptRegistry:
    global _registry
    if _registry is None:
        _registry = PromptRegistry()
    return _registry


def load_prompt(key: str, version: str | None = None) -> PromptAsset:
    return registry().load(key, version)
