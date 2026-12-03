"""Settings loaded from the protected environment credential file."""

import os
from pathlib import Path


def env_file_path():
    directory = os.getenv("CREDENTIALS_DIRECTORY")
    if directory:
        return Path(directory) / "portal-env"
    return Path(__file__).with_name(".env")


def read_env_file(path=None):
    values = {}
    path = Path(path or env_file_path())
    try:
        lines = path.read_text().splitlines()
    except (FileNotFoundError, PermissionError):
        return values
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value
    return values


_FILE_SETTINGS = read_env_file()


def setting(name, default):
    return os.getenv(name, _FILE_SETTINGS.get(name, default))


PORTAL_URL = setting("IITG_PORTAL_URL", "https://agnigarh.iitg.ac.in:1442/login?")
INTERNET_URLS = (
    setting("IITG_INTERNET_CHECK_URL", "https://www.google.com/generate_204"),
    setting("IITG_SECONDARY_CHECK_URL", "https://www.cloudflare.com/cdn-cgi/trace"),
)
REFRESH_INTERVAL = int(setting("IITG_REFRESH_INTERVAL", "1500"))
TIMEOUT = float(setting("IITG_TIMEOUT", "8"))
MAX_BACKOFF = int(setting("IITG_MAX_BACKOFF", "900"))
