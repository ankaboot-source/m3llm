"""``python -m m3llm_tools`` — alias to the CLI entrypoint.

Tolerant of ``m3llm_tools.cli`` being absent until Task 4 lands: prints an
actionable message and exits with the USAGE code instead of a traceback.
"""

import sys

from m3llm_tools.exceptions import ExitCode


def main() -> int:
    try:
        from m3llm_tools.cli import main as cli_main
    except ImportError:
        print(
            "m3llmctl CLI not available yet (m3llm_tools.cli lands in Task 4). "
            "Use `python -m m3llm_tools.manifest` for manifest operations.",
            file=sys.stderr,
        )
        return int(ExitCode.USAGE)
    return cli_main()


if __name__ == "__main__":
    raise SystemExit(main())
