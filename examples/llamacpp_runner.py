#!/usr/bin/env python3
"""Local llama.cpp chat adapter for the ED lab JSON command contract."""

from http.client import HTTPConnection
import json
import sys


CLAIM_FIELDS = {
    "disposition": {"type": "string"},
    "n": {"type": "integer"},
    "median_minutes": {"type": "number"},
}


def object_schema(properties):
    return {"type": "object", "properties": properties, "required": list(properties),
            "additionalProperties": False}


def main():
    message = json.load(sys.stdin)
    reporting = message["role"] == "report"
    schema = object_schema({"claims": {"type": "array", "items": object_schema(CLAIM_FIELDS)}})
    if not reporting:
        schema = object_schema({"accept": {"type": "boolean"}})
    instruction = message["instruction"]
    if reporting:
        instruction = instruction.replace("a JSON array of claims", "a JSON object with a claims array")
    body = {
        "messages": [
            {"role": "system", "content": instruction},
            {"role": "user", "content": json.dumps(message["input"])},
        ],
        "stream": False,
        "temperature": 0,
        "seed": 42,
        "max_tokens": 256,
        "response_format": {"type": "json_object", "schema": schema},
    }
    conn = HTTPConnection("127.0.0.1", 18881, timeout=55)
    try:
        conn.request("POST", "/v1/chat/completions", json.dumps(body),
                     {"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f"Local model server returned HTTP {response.status}.")
        raw = response.read(256_001)
        if len(raw) > 256_000:
            raise ValueError("Local model response exceeded the size limit.")
        result = json.loads(raw)
        content = result["choices"][0]["message"]["content"]
        try:
            decoded = json.loads(content)
        except json.JSONDecodeError:
            print(content, end="")
            return
        json.dump(decoded.get("claims") if reporting and isinstance(decoded, dict) else decoded,
                  sys.stdout)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
