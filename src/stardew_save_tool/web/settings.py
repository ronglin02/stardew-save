"""Persistent, server-side settings for the optional Stardew agent.

The public representation deliberately differs from the on-disk representation:
provider and proxy secrets are needed by the server, but are never serialized back
to a browser.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile
import threading
from typing import Any, Mapping
from urllib.parse import urlsplit, urlunsplit


CONFIG_VERSION = 1
PROXY_MODES = frozenset({"off", "environment", "custom"})


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def validate_url(
    value: str,
    *,
    field_name: str = "URL",
    allow_credentials: bool = False,
) -> str:
    """Validate and normalize an HTTP(S) URL without leaking it in errors.

    Base URLs may include a path such as ``/v1``. Query strings and fragments are
    rejected because they make endpoint joining ambiguous. Proxy URLs may opt in
    to username/password credentials via ``allow_credentials``.
    """

    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} 不能为空")
    raw = value.strip()
    try:
        parsed = urlsplit(raw)
        port = parsed.port  # Force validation of malformed ports.
    except ValueError as exc:
        raise ValueError(f"{field_name} 格式无效") from exc
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
        raise ValueError(f"{field_name} 必须是有效的 http/https 地址")
    if (parsed.username is not None or parsed.password is not None) and not allow_credentials:
        raise ValueError(f"{field_name} 不允许包含用户名或密码")
    if parsed.query or parsed.fragment:
        raise ValueError(f"{field_name} 不允许包含查询参数或片段")

    # Rebuild the netloc so a mixed-case scheme/hostname and a trailing slash do
    # not result in needless configuration revisions. Preserve proxy credentials.
    if allow_credentials and parsed.username is not None:
        userinfo = parsed.username
        if parsed.password is not None:
            userinfo += f":{parsed.password}"
        netloc = f"{userinfo}@{parsed.hostname}"
    else:
        netloc = parsed.hostname
    if ":" in parsed.hostname and not parsed.hostname.startswith("["):
        netloc = netloc.rsplit("@", 1)[0] + "@[" + parsed.hostname + "]" if "@" in netloc else f"[{parsed.hostname}]"
    if port is not None:
        netloc += f":{port}"
    path = parsed.path.rstrip("/")
    return urlunsplit((parsed.scheme.lower(), netloc, path, "", ""))


def mask_url(value: str) -> str:
    """Return a hostname-only mask such as ``cpa******vip``.

    The scheme, credentials, port, path, query and fragment are all discarded.
    No invalid input is echoed back to the caller.
    """

    try:
        hostname = (urlsplit(value).hostname or "").strip(".").lower()
    except (TypeError, ValueError):
        hostname = ""
    if not hostname:
        return ""
    labels = hostname.split(".")
    prefix = labels[0][:3]
    suffix = labels[-1] if len(labels) > 1 else hostname[-3:]
    return f"{prefix}******{suffix}"


@dataclass(frozen=True)
class AgentConfig:
    """Complete server-side configuration, including private credentials."""

    base_url: str = field(default="", repr=False)
    api_key: str = field(default="", repr=False)
    model: str = ""
    proxy_mode: str = "off"
    proxy_url: str = field(default="", repr=False)
    updated_at: str = ""
    version: int = CONFIG_VERSION

    @property
    def is_configured(self) -> bool:
        return bool(self.base_url and self.api_key and self.model)

    def validate(self, *, require_complete: bool = False) -> "AgentConfig":
        if self.version != CONFIG_VERSION:
            raise ValueError("不支持的 Agent 配置版本")
        if self.proxy_mode not in PROXY_MODES:
            raise ValueError("代理模式必须是 off、environment 或 custom")
        base_url = validate_url(self.base_url, field_name="Base URL") if self.base_url else ""
        proxy_url = (
            validate_url(self.proxy_url, field_name="代理 URL", allow_credentials=True)
            if self.proxy_url
            else ""
        )
        model = self.model.strip()
        api_key = self.api_key.strip()
        if len(model) > 200:
            raise ValueError("模型名称过长")
        if len(api_key) > 8192:
            raise ValueError("API Key 过长")
        if self.proxy_mode == "custom" and not proxy_url:
            raise ValueError("custom 代理模式需要代理 URL")
        if require_complete and not (base_url and api_key and model):
            raise ValueError("请先配置 Base URL、API Key 和模型名称")
        return replace(
            self,
            base_url=base_url,
            api_key=api_key,
            model=model,
            proxy_url=proxy_url,
        )

    def to_storage_dict(self) -> dict[str, Any]:
        """Serialize for the permission-restricted server-side file only."""

        return {
            "version": self.version,
            "base_url": self.base_url,
            "api_key": self.api_key,
            "model": self.model,
            "proxy_mode": self.proxy_mode,
            "proxy_url": self.proxy_url,
            "updated_at": self.updated_at,
        }

    def to_public_dict(self) -> dict[str, Any]:
        """Serialize the browser-safe status; no secret or full URL is returned."""

        return {
            "base_url_configured": bool(self.base_url),
            "base_url_masked": mask_url(self.base_url) if self.base_url else "",
            "api_key_configured": bool(self.api_key),
            "model": self.model,
            "proxy": {
                "mode": self.proxy_mode,
                "url_configured": bool(self.proxy_url),
                "url_masked": mask_url(self.proxy_url) if self.proxy_url else "",
            },
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_storage_dict(cls, value: Mapping[str, Any]) -> "AgentConfig":
        if not isinstance(value, Mapping):
            raise ValueError("Agent 配置文件必须是 JSON 对象")
        config = cls(
            version=int(value.get("version", CONFIG_VERSION)),
            base_url=str(value.get("base_url") or ""),
            api_key=str(value.get("api_key") or ""),
            model=str(value.get("model") or ""),
            proxy_mode=str(value.get("proxy_mode") or "off"),
            proxy_url=str(value.get("proxy_url") or ""),
            updated_at=str(value.get("updated_at") or ""),
        )
        return config.validate(require_complete=False)


def merge_config(current: AgentConfig, draft: Mapping[str, Any]) -> AgentConfig:
    """Merge an admin form draft without replacing stored values with blanks.

    Missing, ``None`` and blank string values mean "keep the current value". This
    is especially important because the browser never receives the original API
    key or Base URL.  The exception is a transport change: changing the provider
    origin or active proxy without submitting a fresh key clears the old key.
    This prevents an authenticated browser from redirecting an already-stored
    bearer credential to a different server. Explicit ``clear_api_key`` /
    ``clear_proxy_url`` flags are available without overloading blank fields.
    """

    if not isinstance(draft, Mapping):
        raise ValueError("配置草稿必须是对象")

    values: dict[str, Any] = {
        "base_url": current.base_url,
        "api_key": current.api_key,
        "model": current.model,
        "proxy_mode": current.proxy_mode,
        "proxy_url": current.proxy_url,
        "updated_at": current.updated_at,
        "version": current.version,
    }
    fresh_api_key = False
    for key in ("base_url", "api_key", "model", "proxy_url"):
        candidate = draft.get(key)
        if isinstance(candidate, str) and candidate.strip():
            values[key] = candidate.strip()
            if key == "api_key":
                fresh_api_key = True
        elif candidate is not None and not isinstance(candidate, str):
            raise ValueError(f"{key} 必须是字符串")
    if draft.get("clear_api_key") is True:
        values["api_key"] = ""
    if draft.get("clear_proxy_url") is True:
        values["proxy_url"] = ""
    if draft.get("proxy_mode") is not None:
        mode = str(draft["proxy_mode"]).strip()
        if mode:
            values["proxy_mode"] = mode

    merged = AgentConfig(**values).validate(require_complete=False)
    checked_current = current.validate(require_complete=False)
    transport_changed = (
        merged.base_url != checked_current.base_url
        or merged.proxy_mode != checked_current.proxy_mode
        or (
            merged.proxy_mode == "custom"
            and merged.proxy_url != checked_current.proxy_url
        )
    )
    if transport_changed and not fresh_api_key:
        merged = replace(merged, api_key="")
    return merged


class ConfigStore:
    """Thread-safe, atomic JSON store for :class:`AgentConfig`."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._lock = threading.RLock()

    def load(self) -> AgentConfig:
        with self._lock:
            if not self.path.exists():
                return AgentConfig()
            try:
                raw = self.path.read_text(encoding="utf-8")
                value = json.loads(raw)
            except (OSError, json.JSONDecodeError) as exc:
                raise ValueError("Agent 配置文件读取失败") from exc
            return AgentConfig.from_storage_dict(value)

    def save(self, config: AgentConfig) -> AgentConfig:
        with self._lock:
            checked = config.validate(require_complete=False)
            checked = replace(checked, updated_at=_utc_now())
            self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            payload = json.dumps(
                checked.to_storage_dict(),
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            ).encode("utf-8") + b"\n"
            temp_path: Path | None = None
            try:
                descriptor, raw_temp = tempfile.mkstemp(
                    prefix=f".{self.path.name}.",
                    suffix=".tmp",
                    dir=self.path.parent,
                )
                temp_path = Path(raw_temp)
                try:
                    os.fchmod(descriptor, 0o600)
                except (AttributeError, OSError):  # Windows uses its ACL instead.
                    pass
                with os.fdopen(descriptor, "wb") as handle:
                    handle.write(payload)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(temp_path, self.path)
                temp_path = None
                os.chmod(self.path, 0o600)
                # Persist the directory entry where the platform supports it.
                try:
                    directory_fd = os.open(self.path.parent, os.O_RDONLY)
                    try:
                        os.fsync(directory_fd)
                    finally:
                        os.close(directory_fd)
                except OSError:
                    pass
            except OSError as exc:
                raise ValueError("Agent 配置文件保存失败") from exc
            finally:
                if temp_path is not None:
                    try:
                        temp_path.unlink()
                    except FileNotFoundError:
                        pass
            return checked

    def preview(self, draft: Mapping[str, Any]) -> AgentConfig:
        with self._lock:
            return merge_config(self.load(), draft)

    def merge_and_save(self, draft: Mapping[str, Any]) -> AgentConfig:
        with self._lock:
            return self.save(merge_config(self.load(), draft))


__all__ = [
    "AgentConfig",
    "CONFIG_VERSION",
    "ConfigStore",
    "PROXY_MODES",
    "mask_url",
    "merge_config",
    "validate_url",
]
