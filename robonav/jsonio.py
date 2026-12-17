"""Strict, bounded JSON decoding shared across local data entry points."""
import json
from math import isfinite

MAX_DEPTH = 32


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key.")
        result[key] = value
    return result


def _constant(_):
    raise ValueError("Non-finite JSON numbers are not supported.")


def _float(text):
    value = float(text)
    if not isfinite(value):
        raise ValueError("Non-finite JSON numbers are not supported.")
    return value


def decode_json(raw: bytes, *, max_bytes: int):
    """Reject oversized, ambiguous, non-finite and excessively nested JSON."""
    if type(raw) is not bytes or not 1 <= len(raw) <= max_bytes:
        raise ValueError("JSON input is empty or exceeds the size limit.")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs,
                           parse_constant=_constant, parse_float=_float)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Invalid UTF-8 JSON input.") from exc
    stack = [(value, 0)]
    while stack:
        item, depth = stack.pop()
        if depth > MAX_DEPTH:
            raise ValueError("JSON nesting exceeds the depth limit.")
        if isinstance(item, dict):
            stack.extend((child, depth+1) for child in item.values())
        elif isinstance(item, list):
            stack.extend((child, depth+1) for child in item)
    return value
