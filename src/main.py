"""You Dispatcher - Gitea Agent Issue Dispatcher."""
from __future__ import annotations

import asyncio
import logging
import sys
import uvicorn
from pathlib import Path

from src.config import Config
from src.scheduler.loop import Scheduler
from src.ui.app import create_app

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def main():
    config_path = "dispatcher.yaml"
    if len(sys.argv) > 1:
        config_path = sys.argv[1]

    config = Config.load(config_path)
    scheduler = Scheduler(config)

    # Start UI server in background
    if config.ui_enabled:
        ui_app = create_app(config)
        ui_app.state.scheduler = scheduler
        ui_app.state.config = config

        # Run UI as background task
        import threading
        def run_ui():
            uvicorn.run(ui_app, host=config.ui_host, port=config.ui_port, log_level="warning")

        threading.Thread(target=run_ui, daemon=True).start()
        logger.info(f"UI starting at http://{config.ui_host}:{config.ui_port}")

    # Run scheduler
    await scheduler.run()


if __name__ == "__main__":
    asyncio.run(main())
