#!/usr/bin/env python3
"""Management CLI for Repetitor Studio: runserver, seed, reset-db, test."""

import argparse
import os
import sys
import unittest

from backend.app import create_server
from backend.config import get_config
from backend.db.connection import init_db
from backend.db.seed import seed_demo_data


def cmd_runserver(host: str, port: int, auto_seed: bool) -> int:
    os.environ["REPETITOR_HOST"] = host
    os.environ["REPETITOR_PORT"] = str(port)
    config = get_config()
    init_db(config)
    if auto_seed:
        seeded = seed_demo_data(config, force=False)
        if seeded:
            print("[seed] Загружен демонстрационный набор данных и PDF-конспекты.")

    server, _ = create_server(config)
    print(f"Репетитор.Студия запущена: http://{config.host}:{config.port}")
    print("Нажмите Ctrl+C для остановки сервера.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nСервер остановлен.")
    finally:
        server.server_close()
    return 0


def cmd_seed(force: bool) -> int:
    config = get_config()
    seeded = seed_demo_data(config, force=force)
    if seeded:
        print("База данных заполнена тестовыми данными.")
    else:
        print("База данных уже содержит записи. Используйте --force для сброса и перезаписи.")
    return 0


def cmd_test() -> int:
    loader = unittest.TestLoader()
    suite = loader.discover("tests", pattern="test_*.py")
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    return 0 if result.wasSuccessful() else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Управление проектом Репетитор.Студия")
    sub = parser.add_subparsers(dest="command", required=True)

    run_p = sub.add_parser("runserver", help="Запустить веб-сервер")
    run_p.add_argument("--host", default=os.environ.get("REPETITOR_HOST", "127.0.0.1"))
    run_p.add_argument("--port", type=int, default=int(os.environ.get("REPETITOR_PORT", "8080")))
    run_p.add_argument("--no-seed", action="store_true", help="Не заполнять БД демо-данными при старте")

    seed_p = sub.add_parser("seed", help="Заполнить базу демо-данными")
    seed_p.add_argument("--force", action="store_true", help="Очистить текущие данные и создать заново")

    sub.add_parser("test", help="Запустить автотесты")

    args = parser.parse_args()
    if args.command == "runserver":
        return cmd_runserver(args.host, args.port, auto_seed=not args.no_seed)
    if args.command == "seed":
        return cmd_seed(force=args.force)
    if args.command == "test":
        return cmd_test()
    return 1


if __name__ == "__main__":
    sys.exit(main())
