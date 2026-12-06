# db/seed/seed.py

import os
import sys

from core import config


def check_demo_only() -> None:
    """Refuse de tourner hors de la base DEMO."""
    if config.ENVIRONMENT != "DEMO":
        sys.exit(f"Seed refusé : ENVIRONMENT={config.ENVIRONMENT!r} (attendu : DEMO).")
    same_db = os.getenv("DB_NAME_PROD") == config.DB_PARAMS["db_name"]
    same_host = os.getenv("HOST_PROD") == config.DB_PARAMS["host"]
    if os.getenv("DB_NAME_PROD") and same_db and same_host:
        sys.exit("Seed refusé : le bloc DEMO pointe sur la même base que PROD.")