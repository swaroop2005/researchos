import asyncio
import os


async def main() -> None:
    queue = os.getenv("WORKER_QUEUE", "default")
    print(f"ResearchOS {queue} worker scaffold is running", flush=True)
    while True:
        await asyncio.sleep(60)


if __name__ == "__main__":
    asyncio.run(main())
