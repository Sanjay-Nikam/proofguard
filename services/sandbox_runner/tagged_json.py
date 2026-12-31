"""Read and write the tagged JSON representation used by tagged_json.ts."""

from enum import Enum
import json
import math
from typing import Any


class _Undefined(Enum):
    VALUE = "undefined"


UNDEFINED = _Undefined.VALUE


def encode_tagged(value: Any) -> Any:
    if value is UNDEFINED:
        return {"$pg": "undefined"}
    if isinstance(value, float):
        if math.isnan(value):
            return {"$pg": "number", "value": "NaN"}
        if math.isinf(value):
            return {"$pg": "number", "value": "Infinity" if value > 0 else "-Infinity"}
        if value == 0 and math.copysign(1, value) < 0:
            return {"$pg": "number", "value": "-0"}
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    if isinstance(value, (list, tuple)):
        return {"$pg": "array", "value": [encode_tagged(item) for item in value]}
    if isinstance(value, dict) and all(isinstance(key, str) for key in value):
        return {"$pg": "object", "value": [[key, encode_tagged(item)] for key, item in value.items()]}
    raise TypeError("Unsupported value for tagged JSON")


def decode_tagged(value: Any) -> Any:
    if not isinstance(value, dict):
        return value
    tag = value["$pg"]
    if tag == "undefined":
        return UNDEFINED
    if tag == "number":
        return {"NaN": float("nan"), "Infinity": float("inf"),
                "-Infinity": float("-inf"), "-0": -0.0}[value["value"]]
    if tag == "array":
        return [decode_tagged(item) for item in value["value"]]
    if tag == "object":
        return {key: decode_tagged(item) for key, item in value["value"]}
    raise ValueError(f"Unknown tagged JSON value: {tag}")


def dumps(value: Any) -> str:
    return json.dumps(encode_tagged(value), allow_nan=False, ensure_ascii=False)


def loads(text: str) -> Any:
    return decode_tagged(json.loads(text))
