"""Namespace-tolerant helpers for Microsoft's XML serialization shape."""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from xml.etree.ElementTree import Element


QUALIFIED_ID_RE = re.compile(r"^\([^)]*\)(.+)$")


def local_name(name: str) -> str:
    """Strip either ``{namespace}`` or ``prefix:`` from a tag/attribute."""

    if "}" in name:
        name = name.rsplit("}", 1)[1]
    if ":" in name:
        name = name.rsplit(":", 1)[1]
    return name


def children(element: Element | None, name: str | None = None) -> list[Element]:
    if element is None:
        return []
    result = list(element)
    if name is not None:
        result = [node for node in result if local_name(node.tag) == name]
    return result


def child(element: Element | None, name: str) -> Element | None:
    for node in children(element):
        if local_name(node.tag) == name:
            return node
    return None


def descendants(element: Element | None, name: str | None = None) -> Iterator[Element]:
    if element is None:
        return
    for node in element.iter():
        if node is element:
            continue
        if name is None or local_name(node.tag) == name:
            yield node


def first_descendant(element: Element | None, name: str) -> Element | None:
    return next(descendants(element, name), None)


def clean_text(value: str | None, default: str = "") -> str:
    return value.strip() if value and value.strip() else default


def text(element: Element | None, default: str = "") -> str:
    return clean_text(element.text if element is not None else None, default)


def child_text(element: Element | None, name: str, default: str = "") -> str:
    return text(child(element, name), default)


def descendant_text(element: Element | None, name: str, default: str = "") -> str:
    return text(first_descendant(element, name), default)


def attribute(element: Element | None, name: str, default: str = "") -> str:
    if element is None:
        return default
    for key, value in element.attrib.items():
        if local_name(key) == name:
            return value
    return default


def type_name(element: Element | None) -> str:
    return attribute(element, "type", local_name(element.tag) if element is not None else "")


def as_int(value: object, default: int = 0) -> int:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return default


def as_float(value: object, default: float = 0.0) -> float:
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return default


def as_bool(value: object, default: bool = False) -> bool:
    normalized = str(value).strip().lower()
    if normalized in {"true", "1", "yes"}:
        return True
    if normalized in {"false", "0", "no"}:
        return False
    return default


def first_leaf_text(element: Element | None, default: str = "") -> str:
    """Return the first non-empty scalar in a serializer wrapper."""

    if element is None:
        return default
    own = text(element)
    if own:
        return own
    for node in element.iter():
        if node is element:
            continue
        value = text(node)
        if value and not list(node):
            return value
    return default


def dictionary_items(container: Element | None) -> Iterator[tuple[str, Element]]:
    """Yield ``(key, value_element)`` from serialized ``item/key/value`` maps."""

    for item in children(container, "item"):
        key_node = child(item, "key")
        value_node = child(item, "value")
        key = first_leaf_text(key_node)
        if key and value_node is not None:
            yield key, value_node


def scalar_dictionary(container: Element | None) -> dict[str, str]:
    return {key: first_leaf_text(value) for key, value in dictionary_items(container)}


def leaf_values(element: Element | None, names: Iterable[str] | None = None) -> list[str]:
    allowed = set(names) if names is not None else None
    values: list[str] = []
    if element is None:
        return values
    for node in element.iter():
        if node is element or list(node):
            continue
        if allowed is None or local_name(node.tag) in allowed:
            value = text(node)
            if value:
                values.append(value)
    return values


def normalize_item_id(raw: str) -> str:
    """Normalize 1.6 qualified IDs such as ``(O)145`` to ``145``."""

    value = raw.strip()
    match = QUALIFIED_ID_RE.match(value)
    return match.group(1) if match else value

