import pickle
import sys

from quant_research_agent.sandbox import _compile_positions_direct


def main() -> int:
    input_path, result_path = sys.argv[1], sys.argv[2]
    with open(input_path, "rb") as handle:
        code, prices, timeout_seconds = pickle.load(handle)
    try:
        payload = ("ok", _compile_positions_direct(code, prices, timeout_seconds))
    except Exception as exc:
        payload = ("error", f"{type(exc).__name__}: {exc}")
    with open(result_path, "wb") as handle:
        pickle.dump(payload, handle)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
