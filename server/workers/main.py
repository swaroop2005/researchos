from arq import run_worker
from arq.connections import RedisSettings

from server.domain.runs.service import execute_run
from server.infra.config import settings


async def execute_compute(_: dict, project_id: str, run_id: str) -> None:
    await execute_run(project_id, run_id)


class WorkerSettings:
    functions = [execute_compute]
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    queue_name = "compute"


if __name__ == "__main__":
    run_worker(WorkerSettings)
