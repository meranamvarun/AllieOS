"""Optional accounts for the loopback evaluation server. No shared default passwords."""

import base64
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import secrets


@dataclass(frozen=True)
class Account:
    name: str
    role: str
    digest: str
    doctor_id: str | None = None


def issue(directory: Path, name: str, role: str, doctor_id: str | None) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name):
        raise ValueError("choose a simple account name")
    if role not in {"reader", "registrar", "reporter"} or bool(doctor_id) != (
        role == "reporter"
    ):
        raise ValueError("only reporter accounts require a doctor ID")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    password = secrets.token_urlsafe(32)
    record = Account(
        name, role, hashlib.sha256(password.encode()).hexdigest(), doctor_id
    )
    path = directory / f"{name}.json"
    with open(
        path, "x", encoding="utf-8", opener=lambda p, flags: os.open(p, flags, 0o600)
    ) as stream:
        json.dump(vars(record), stream)
    return password


def load_accounts(directory: Path) -> dict[str, Account]:
    accounts = {}
    for path in directory.glob("*.json"):
        record = Account(**json.loads(path.read_text(encoding="utf-8")))
        if record.name != path.stem or record.role not in {
            "reader",
            "registrar",
            "reporter",
        }:
            raise ValueError(f"invalid account file: {path}")
        if (record.role == "reporter") != bool(record.doctor_id):
            raise ValueError(f"invalid doctor binding: {path}")
        accounts[record.name] = record
    if not accounts:
        raise ValueError("no evaluation accounts found")
    return accounts


def authenticate(header: str, accounts: dict[str, Account]) -> Account | None:
    scheme, _, value = header.partition(" ")
    if scheme.lower() != "basic":
        return None
    try:
        name, password = base64.b64decode(value, validate=True).decode().split(":", 1)
    except ValueError:
        return None
    record = accounts.get(name)
    if record and secrets.compare_digest(
        record.digest, hashlib.sha256(password.encode()).hexdigest()
    ):
        return record
    return None
