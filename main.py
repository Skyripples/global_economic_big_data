from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List


PROJECT_ROOT = Path(__file__).resolve().parent
MODULE_DIR = PROJECT_ROOT / "module"

FINANCIAL_DOWNLOADERS: Dict[str, str] = {
    "equity_index": "download_equity_index.py",
    "equities": "download_equities.py",
    "rate": "download_rate.py",
    "bond": "download_bonds.py",
    "fx": "download_fx.py",
    "commodities": "download_commoities.py",
    "crypto": "download_crypto.py",
    "macro": "download_marco.py",
}


def _parse_categories(value: str) -> List[str]:
    text = value.strip().lower()
    if not text or text == "all":
        return list(FINANCIAL_DOWNLOADERS.keys())

    requested = [item.strip().lower() for item in text.split(",") if item.strip()]
    unknown = [item for item in requested if item not in FINANCIAL_DOWNLOADERS]
    if unknown:
        valid = ", ".join(FINANCIAL_DOWNLOADERS.keys())
        raise SystemExit(f"Unknown categories: {', '.join(unknown)}. Valid categories: {valid}")
    return requested


def _run_script(script_path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script_path)],
        cwd=str(PROJECT_ROOT),
        text=True,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Batch run 8 financial download modules and write raw + standardized CSV outputs into data/."
    )
    parser.add_argument(
        "--categories",
        default="all",
        help="Comma-separated categories to run. Default: all. "
        "Options: equity_index,equities,rate,bond,fx,commodities,crypto,macro",
    )
    parser.add_argument(
        "--stop-on-error",
        action="store_true",
        help="Stop immediately when a category download module fails.",
    )
    args = parser.parse_args()

    categories = _parse_categories(args.categories)
    results = []

    print(f"[start] categories={categories}")

    for category in categories:
        script_name = FINANCIAL_DOWNLOADERS[category]
        script_path = MODULE_DIR / script_name
        started_at = time.time()

        if not script_path.exists():
            message = f"missing script: {script_path}"
            print(f"[error] category={category} {message}")
            results.append(
                {
                    "category": category,
                    "script": script_name,
                    "status": "error",
                    "elapsed_seconds": 0.0,
                    "error": message,
                }
            )
            if args.stop_on_error:
                break
            continue

        print(f"[running] category={category} script={script_name}")
        completed = _run_script(script_path)
        elapsed = round(time.time() - started_at, 2)

        if completed.stdout:
            print(completed.stdout.rstrip())
        if completed.stderr:
            print(completed.stderr.rstrip())

        if completed.returncode == 0:
            print(f"[done] category={category} elapsed={elapsed}s")
            results.append(
                {
                    "category": category,
                    "script": script_name,
                    "status": "success",
                    "elapsed_seconds": elapsed,
                    "error": "",
                }
            )
            continue

        error_message = f"exit_code={completed.returncode}"
        print(f"[error] category={category} {error_message}")
        results.append(
            {
                "category": category,
                "script": script_name,
                "status": "error",
                "elapsed_seconds": elapsed,
                "error": error_message,
            }
        )
        if args.stop_on_error:
            break

    success_count = sum(1 for item in results if item["status"] == "success")
    error_count = sum(1 for item in results if item["status"] == "error")

    print("[summary]")
    print(
        {
            "categories_requested": categories,
            "success_count": success_count,
            "error_count": error_count,
            "results": results,
        }
    )

    if error_count:
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Interrupted by user.")
        sys.exit(130)
