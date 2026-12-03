"""Run SDK experiments outside Agent Server's event-loop blocking checks."""

import subprocess
import sys


def run_webhook_benchmark(dataset_name: str, evaluation_profile: str):
    subprocess.run(
        [sys.executable, "-m", __name__, dataset_name, evaluation_profile],
        check=True,
    )


if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv()
    from langfuse import get_client
    from ai_eval.benchmarks.benchmark import run_benchmark

    try:
        result = run_benchmark(sys.argv[1], sys.argv[2])
        print(result.dataset_run_url, flush=True)
    finally:
        get_client().flush()
