# This file is used for experimentation and testing purposes
"""
python src/chathat/playground.py
docker compose -f compose.yaml -f compose.dev.yaml exec api python src/chathat/playground.py

"""

import time
from typing import TypeVar

import anyio
from anyio import CapacityLimiter, to_thread


def slow_work(name: str) -> str:
    print(f"Starting work: {name}")
    time.sleep(2)
    print(f"Finished work: {name}")
    return name


async def main():
    limiter = CapacityLimiter(1)

    async def run(name: str):
        result = await to_thread.run_sync(slow_work, name, limiter=limiter)
        print(f"Got {result}")

    async with anyio.create_task_group() as tasks:
        tasks.start_soon(run, "A")
        tasks.start_soon(run, "B")


if __name__ == "__main__":
    print("Running playground...\n")
    anyio.run(main)
    print("\nPlayground finished..")
