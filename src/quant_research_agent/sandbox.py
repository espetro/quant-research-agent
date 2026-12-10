from __future__ import annotations

import os
import pickle
import signal
import subprocess
import sys
import tempfile
import threading
from contextlib import contextmanager

import numpy as np
import pandas as pd


class SandboxError(RuntimeError):
    pass


@contextmanager
def time_limit(seconds: int):
    def handler(signum, frame):
        raise TimeoutError(f"strategy execution exceeded {seconds}s")

    old = signal.signal(signal.SIGALRM, handler)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)


def safe_import(name, globals=None, locals=None, fromlist=(), level=0):
    if name in {"numpy", "pandas"} or name.startswith("numpy.") or name.startswith("pandas."):
        return __import__(name, globals, locals, fromlist, level)
    raise ImportError(f"import blocked in strategy sandbox: {name}")


SAFE_BUILTINS = {
    "abs": abs,
    "all": all,
    "any": any,
    "bool": bool,
    "dict": dict,
    "enumerate": enumerate,
    "float": float,
    "int": int,
    "isinstance": isinstance,
    "len": len,
    "list": list,
    "max": max,
    "min": min,
    "range": range,
    "round": round,
    "set": set,
    "str": str,
    "sum": sum,
    "tuple": tuple,
    "zip": zip,
    "__import__": safe_import,
}


def _compile_positions_direct(
    code: str, prices: pd.DataFrame, timeout_seconds: int
) -> pd.DataFrame:
    namespace: dict[str, object] = {}
    globals_dict = {
        "__builtins__": SAFE_BUILTINS,
        "np": np,
        "pd": pd,
        "numpy": np,
        "pandas": pd,
    }
    try:
        with time_limit(timeout_seconds):
            exec(compile(code, "<strategy>", "exec"), globals_dict, namespace)
            fn = namespace.get("signal") or globals_dict.get("signal")
            if not callable(fn):
                raise SandboxError("strategy must define signal(df)")
            positions = fn(prices.copy())
    except TimeoutError as exc:
        raise SandboxError(str(exc)) from exc
    except Exception as exc:
        raise SandboxError(f"strategy failed: {type(exc).__name__}: {exc}") from exc

    if not isinstance(positions, pd.DataFrame):
        raise SandboxError("signal(df) must return a pandas DataFrame")
    aligned = positions.reindex_like(prices).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    return aligned.clip(-1.0, 1.0)


def compile_positions(code: str, prices: pd.DataFrame, timeout_seconds: int = 10) -> pd.DataFrame:
    if threading.current_thread() is threading.main_thread():
        return _compile_positions_direct(code, prices, timeout_seconds)

    input_fd, input_path = tempfile.mkstemp(prefix="quant-sandbox-input-")
    output_fd, result_path = tempfile.mkstemp(prefix="quant-sandbox-output-")
    os.close(output_fd)
    with os.fdopen(input_fd, "wb") as handle:
        pickle.dump((code, prices, timeout_seconds), handle)
    try:
        subprocess.run(
            [sys.executable, "-m", "quant_research_agent.sandbox_worker", input_path, result_path],
            timeout=timeout_seconds + 2,
            capture_output=True,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise SandboxError(f"strategy execution exceeded {timeout_seconds}s") from exc
    finally:
        if os.path.exists(input_path):
            os.unlink(input_path)
    try:
        with open(result_path, "rb") as handle:
            status, payload = pickle.load(handle)
    except Exception as exc:
        raise SandboxError("strategy worker exited without a result") from exc
    finally:
        if os.path.exists(result_path):
            os.unlink(result_path)
    if status == "error":
        raise SandboxError(f"strategy failed: {payload}")
    return payload
