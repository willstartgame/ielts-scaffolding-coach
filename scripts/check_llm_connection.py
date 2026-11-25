"""Manual smoke check for live LLM API connectivity using .env settings."""

import argparse
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from services.llm_service import LLMSettings, create_llm_gateway
from services.majority_voting import run_majority_voting_diagnostics

SAMPLE_SENTENCE = "Although he go to school, but there is many student."


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify configured LLM provider using a single low-cost sample."
    )
    parser.add_argument(
        "--text",
        default=SAMPLE_SENTENCE,
        help="Short English sentence to run through 1-sample diagnostics.",
    )
    parser.add_argument(
        "--samples",
        type=int,
        default=1,
        help="Number of Majority Voting samples (default: 1 to save quota).",
    )
    args = parser.parse_args()

    settings = LLMSettings.from_env()
    print(
        f"[config] primary_provider={settings.provider} "
        f"fallback_provider={settings.fallback_provider or 'none'} "
        f"gemini_key_set={bool(settings.gemini_api_key)} "
        f"openai_key_set={bool(settings.openai_api_key)}"
    )

    gateway = create_llm_gateway(settings)
    result = run_majority_voting_diagnostics(
        args.text,
        gateway=gateway,
        num_samples=args.samples,
    )
    print(
        f"[result] provider={result.provider} model={result.model} "
        f"used_fallback={result.used_fallback} latency_ms={result.total_latency_ms:.2f} "
        f"tokens={result.token_usage}"
    )
    for edit in result.consensus_edits:
        print(
            f"  - {edit.edit_id} [{edit.errant_code}] ({edit.vote_ratio}) "
            f"'{edit.original_text}' -> '{edit.suggestion}' "
            f"[{edit.start_char}:{edit.end_char}]"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
