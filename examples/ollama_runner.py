#!/usr/bin/env python3
"""Optional local runner for the reporting and verification agents."""
from http.client import HTTPConnection
import json
import os
import re
import sys


def main():
    model = os.environ.get("EDLAB_OLLAMA_MODEL", "")
    if not re.fullmatch(r"[a-zA-Z0-9_.:-]+", model) or "cloud" in model.lower():
        raise ValueError("Set EDLAB_OLLAMA_MODEL to an installed local model tag.")
    message = json.load(sys.stdin)
    body = {
        "model": model,
        "system": message["instruction"],
        "prompt": json.dumps(message["input"]),
        "stream": False,
        "options": {"temperature": 0, "num_predict": 1024},
    }
    conn = HTTPConnection("127.0.0.1", 11434, timeout=55)
    try:
        conn.request("POST", "/api/generate", json.dumps(body),
                     {"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f"Local model server returned HTTP {response.status}.")
        raw = response.read(256_001)
        if len(raw) > 256_000:
            raise ValueError("Local model response exceeded the size limit.")
        result = json.loads(raw)
        json.dump(json.loads(result["response"]), sys.stdout)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
