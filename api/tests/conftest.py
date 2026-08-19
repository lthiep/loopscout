import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DEV_AUTH_ENABLED", "true")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./test_loopscout.db")
os.environ.setdefault("GRAPHOPPER_API_KEY", "")
