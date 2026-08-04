"""Run one real OpenAI-backed agent turn from the command line."""

import argparse
import asyncio
from collections.abc import Sequence

from agent_orchestration import RunTurnCommand
from agent_platform import EnvironmentPlatformConfigLoader, PlatformFactory


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prompt", help="User message sent to the agent")
    parser.add_argument(
        "--session-id",
        default="local-agent-session",
        help="Stable STM session identifier",
    )
    return parser.parse_args(argv)


async def run(prompt: str, session_id: str) -> str:
    config = EnvironmentPlatformConfigLoader().load()
    async with await PlatformFactory().create(config) as platform:
        result = await platform.agent_runner.run_turn(
            RunTurnCommand(session_id=session_id, user_input=prompt)
        )
        return result.response


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    response = asyncio.run(run(args.prompt, args.session_id))
    print(response)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
