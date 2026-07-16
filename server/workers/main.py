import os

from arq import run_worker
from arq.connections import RedisSettings

from server.domain.runs.service import execute_run
from server.infra.config import settings


async def execute_compute(_: dict, project_id: str, run_id: str) -> None:
    await execute_run(project_id, run_id)


class WorkerSettings:
    functions = [execute_compute]
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    # The API/default worker must never claim a physics run.  The compute image
    # opts into the dedicated queue through WORKER_QUEUE=compute.
    queue_name = os.getenv("WORKER_QUEUE", "default")


if __name__ == "__main__":
    run_worker(WorkerSettings)
