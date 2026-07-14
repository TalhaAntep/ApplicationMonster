import sys
import asyncio
import json
import logging

# Ensure WindowsProactorEventLoop is configured for Playwright on Windows
if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

from local_bridge.scout import run_scout_cycle

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("run_scout")

async def main():
    logger.info("Executing manual Job Scout CLI cycle...")
    result = await run_scout_cycle()
    print("\n" + "=" * 50)
    print("SCOUT CHECK RESULTS")
    print("=" * 50)
    print(json.dumps(result, indent=2, ensure_ascii=True))
    print("=" * 50)

if __name__ == "__main__":
    asyncio.run(main())
