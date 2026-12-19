"""Bounded local model interface using a user-supplied executable."""

import json
from pathlib import Path
import subprocess

PROMPTS = {
    "report": (
        "Return only a JSON array of claims, one per evidence row, sorted by disposition. "
        "Each claim has exactly disposition (string), n (integer), median_minutes (number). "
        "Copy all values verbatim. Never add explanations or additional claims."
    ),
    "verify": (
        'Compare every claim against the evidence, including coverage and duplicates. '
        'Return only {"accept": true} if every row matches exactly, or {"accept": false}.'
    ),
}


def local_command(executable):
    path = Path(executable).resolve(strict=True)
    if not path.is_file():
        raise ValueError("The model command must be an executable file.")

    def invoke(role, payload):
        message = json.dumps({"role": role, "instruction": PROMPTS[role], "input": payload})
        try:
            result = subprocess.run(
                [str(path)], input=message, capture_output=True, text=True,
                check=True, timeout=60,
            )
        except subprocess.SubprocessError:
            raise ValueError("Local model runner failed.") from None
        if len(result.stdout) > 64_000:
            raise ValueError("Local model output exceeded the reporting limit.")
        return json.loads(result.stdout)

    return invoke
