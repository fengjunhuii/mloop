import argparse, importlib.util, json
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workspace", required=True)
    ap.add_argument("--task", required=True)
    args = ap.parse_args()
    task = json.loads(Path(args.task).read_text(encoding="utf-8"))
    target = Path(args.workspace) / task.get("module", "calculator.py")
    if not target.is_file():
        print(json.dumps({"outcome": "runtime_failure", "reason": "module missing"}))
        return 0
    spec = importlib.util.spec_from_file_location("solution", str(target))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except Exception as error:  # noqa: BLE001 - judge reports, never crashes
        print(json.dumps({"outcome": "runtime_failure", "reason": str(error)}))
        return 0
    cases = task["cases"]
    passed = 0
    for case in cases:
        try:
            if getattr(mod, task["function"])(*case["args"]) == case["expected"]:
                passed += 1
        except Exception:  # noqa: BLE001
            pass
    score = passed / len(cases) if cases else 0.0
    print(json.dumps({"score": score}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
