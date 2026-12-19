#!/usr/bin/env python3
"""Local llama.cpp chat adapter for the ED lab JSON command contract."""

from http.client import HTTPConnection
import json
import sys


def main():
    message = json.load(sys.stdin)
    body = {
        "messages": [
            {"role": "system", "content": message["instruction"]},
            {"role": "user", "content": json.dumps(message["input"])},
        ],
        "stream": False,
        "temperature": 0,
        "seed": 42,
        "max_tokens": 256,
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
        json.dump(json.loads(content), sys.stdout)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
