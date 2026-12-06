import os 

from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parent.parent

load_dotenv(dotenv_path=PROJECT_ROOT/".env")

APP_NAME = os.getenv("APP_NAME","Personal Expense Tracker")

APP_ENV = os.getenv("APP_ENV", "development")


raw_debug = os.getenv("DEBUG", "false").strip().lower()

if raw_debug not in ("true", "false"):

    raise ValueError("Invalid DEBUG value: use 'true' or 'false'.")

DEBUG = raw_debug == "true"


DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL or not DATABASE_URL.strip():

    raise ValueError("DATABASE_URL is required and must be non-empty. Set it in the project-root .env file.")




