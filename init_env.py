"""Tạo khóa ký riêng một lần, không in khóa và không ghi đè .env."""

import os
import secrets
from pathlib import Path


def init_env(path):
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return False
    with os.fdopen(fd, "w", encoding="utf-8") as file:
        file.write(f"SECRET_KEY={secrets.token_hex(32)}\n")
    return True


if __name__ == "__main__":
    created = init_env(Path(__file__).resolve().with_name(".env"))
    print("Đã tạo .env với khóa mới." if created else "Giữ nguyên .env đã có.")
