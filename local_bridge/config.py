import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file if it exists
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

# API Keys
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Configuration Paths
USER_PROFILE_PATH = os.getenv("USER_PROFILE_PATH", str(BASE_DIR / "user_profile.json"))
CV_PATH = os.getenv("CV_PATH", str(BASE_DIR / "cv.pdf"))

# FastAPI Config
PORT = int(os.getenv("PORT", "8000"))
HOST = os.getenv("HOST", "0.0.0.0")

# Browser Configuration
# E.g., C:\\Users\\<Username>\\AppData\\Local\\Google\\Chrome\\User Data
CHROME_USER_DATA_DIR = os.getenv("CHROME_USER_DATA_DIR", None)
HEADLESS = os.getenv("HEADLESS", "false").lower() in ("true", "1", "yes")
