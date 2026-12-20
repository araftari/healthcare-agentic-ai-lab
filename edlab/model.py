"""Bounded interface for an operator-trusted local executable."""

import json
import os
from pathlib import Path
from queue import Empty, Queue
from subprocess import DEVNULL, PIPE, Popen, TimeoutExpired
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic

MAX_RESPONSE_BYTES = 64_000
MODEL_TIMEOUT_SECONDS = 60
RUNNER_ENV = ("PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "EDLAB_OLLAMA_MODEL")


class ModelFailure(ValueError):
    """An identified failure in the local model interface."""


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


def exchange(process, message, responses):
    """Move bytes with a fixed output cap while the caller enforces a deadline."""
    try:
        with process.stdout:
            with process.stdin:
                process.stdin.write(message)
            responses.put(process.stdout.read(MAX_RESPONSE_BYTES + 1))
    except OSError:
        responses.put(None)


def execute_runner(path, message):
    env = {key: os.environ[key] for key in RUNNER_ENV if key in os.environ}
    env["PATH"] = os.pathsep.join(part for part in env.get("PATH", os.defpath).split(os.pathsep)
                                 if os.path.isabs(part))
    deadline = monotonic() + MODEL_TIMEOUT_SECONDS
    responses = Queue(maxsize=1)
    with TemporaryDirectory(prefix="edlab-runner-") as directory:
        try:
            process = Popen([str(path)], stdin=PIPE, stdout=PIPE, stderr=DEVNULL,
                            cwd=directory, env=env)
        except OSError:
            raise ModelFailure("model_execution_failed") from None
        try:
            Thread(target=exchange, args=(process, message, responses), daemon=True).start()
            response = responses.get(timeout=max(0, deadline - monotonic()))
            if response is None:
                raise ModelFailure("model_execution_failed")
            if len(response) > MAX_RESPONSE_BYTES:
                raise ModelFailure("model_output_too_large")
            if process.wait(timeout=max(0, deadline - monotonic())) != 0:
                raise ModelFailure("model_execution_failed")
            return response
        except (Empty, TimeoutExpired):
            raise ModelFailure("model_timeout") from None
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()


def unique_object(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return fields


def reject_constant(value):
    raise ValueError("Unsupported JSON constant")


def strict_json(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                      parse_constant=reject_constant)


def local_command(executable):
    path = Path(executable).resolve(strict=True)
    if not path.is_file():
        raise ValueError("The model command must be an executable file.")

    def invoke(role, payload):
        message = json.dumps({"role": role, "instruction": PROMPTS[role], "input": payload},
                             allow_nan=False).encode("utf-8")
        try:
            return strict_json(execute_runner(path, message))
        except ModelFailure:
            raise
        except (ValueError, RecursionError):
            raise ModelFailure("model_output_invalid_json") from None

    return invoke
