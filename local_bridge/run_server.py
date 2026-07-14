import sys
import asyncio
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import uvicorn

if __name__ == "__main__":
    if sys.platform == 'win32':
        # Force ProactorEventLoop on Windows to support subprocesses in Playwright
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    
    from local_bridge.main import app
    print("Starting uvicorn server with WindowsProactorEventLoopPolicy...")
    uvicorn.run(app, host="127.0.0.1", port=8000, reload=False)
