import re
import sys
from pathlib import Path

import pymysql
import yaml

MYSQL_IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z0-9_]+$")
PLACEHOLDER_PATTERN = re.compile(r"^<.+>$")


def load_config(path: str) -> dict:
    config_path = Path(path)
    if not config_path.exists():
        print("Storage config not found. JSON storage will be used.")
        return {}
    with config_path.open("r", encoding="utf-8") as handle:
        loaded = yaml.safe_load(handle) or {}
    if not isinstance(loaded, dict):
        raise ValueError("storage.yaml must contain a YAML mapping.")
    return loaded


def main() -> int:
    config_path = sys.argv[1] if len(sys.argv) > 1 else "./storage.yaml"
    try:
        config = load_config(config_path)
    except Exception as exc:
        print(f"Storage configuration is invalid: {exc}")
        return 3

    mysql_config = (config.get("storage") or {}).get("mysql") or {}
    if not mysql_config.get("enabled", False):
        print("MySQL is disabled. JSON storage will be used.")
        return 0

    required = ["host", "database", "user", "password"]
    invalid = [
        field
        for field in required
        if not mysql_config.get(field)
        or PLACEHOLDER_PATTERN.fullmatch(str(mysql_config.get(field)))
    ]
    try:
        port = int(mysql_config.get("port", 3306))
    except (TypeError, ValueError):
        invalid.append("port")

    if invalid:
        print("MySQL database details are not configured completely.")
        print(f"Missing or placeholder values: {', '.join(invalid)}.")
        return 4

    database = str(mysql_config["database"])
    if not MYSQL_IDENTIFIER_PATTERN.fullmatch(database):
        print("MySQL database name is invalid. Use letters, numbers, and underscore only.")
        return 3

    try:
        connection = pymysql.connect(
            host=mysql_config["host"],
            port=port,
            user=mysql_config["user"],
            password=mysql_config["password"],
            charset="utf8mb4",
            connect_timeout=int(mysql_config.get("connect_timeout", 5)),
        )
        connection.close()
    except Exception as exc:
        print("Your MySQL database details are incorrect or MySQL is not reachable.")
        print(f"Reason: {exc}")
        return 2

    print("MySQL connection details are valid. MySQL storage will be used.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
