"""Local, opt-in session notes for the AllieOS development harness.

This module records only fields explicitly supplied to ``retro``. It never
discovers or reads model transcripts, repository history, or other projects.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import secrets
import shutil
import statistics
import sys
from pathlib import Path

HARNESS = Path(__file__).resolve().parent
SESSIONS = HARNESS / "sessions"
ARCHIVE = SESSIONS / "consolidated"
TASK_TYPES = ("tooling", "image", "profiles", "pathology", "desktop", "release", "docs", "other")
OUTCOMES = ("completed", "partial", "blocked", "abandoned")
LESSON_TAGS = ("quality", "privacy", "security", "reliability", "workflow")
MAX_LESSONS = 3
RULE_IDS = frozenset(("T1", "T2", "Q1", "Q2", "Q3", "Q4", "C1", "C2"))
ID_RE = re.compile(r"(?:\b(?:UHID|MRN|patient|accession)\s*(?:no\.?|#|:)?\s*[A-Z0-9-]{3,}\b|\b\d{8,}\b|[\w.+-]+@[\w-]+(?:\.[\w-]+)+)", re.I)


def _safe_stem(value: str) -> str:
    """Keep user supplied IDs out of paths except for a short safe token."""
    token = re.sub(r"[^A-Za-z0-9_-]+", "-", value).strip("-_")[:48]
    return token or "session"


def _files() -> list[Path]:
    return sorted(SESSIONS.glob("*.json")) + sorted(ARCHIVE.glob("*.json"))


def _load(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {"_error": "not a JSON object", "_path": path}
    except (OSError, ValueError) as exc:
        return {"_error": str(exc), "_path": path}


def _all() -> list[dict]:
    records = []
    for path in _files():
        item = _load(path)
        item["_path"] = path
        item["_new"] = path.parent == SESSIONS
        records.append(item)
    return sorted(records, key=lambda r: (str(r.get("date", "")), r["_path"].name))


def _lesson(raw: str) -> dict:
    parts = [p.strip() for p in raw.split("|", 2)]
    if len(parts) < 2 or parts[0].lower() not in LESSON_TAGS or not parts[1]:
        raise ValueError(f"lesson format is TAG | RULE | EVIDENCE; tags: {', '.join(LESSON_TAGS)}")
    return {"tag": parts[0].lower(), "rule": parts[1], "evidence": parts[2] if len(parts) > 2 else ""}


def _rule_ids(raw: str) -> list[str]:
    values = [v.upper() for v in re.split(r"[,\s]+", raw or "") if v]
    invalid = sorted(set(values) - RULE_IDS)
    if invalid:
        raise ValueError(f"unknown AllieOS rule IDs: {', '.join(invalid)}")
    return values


def cmd_retro(args) -> int:
    try:
        lessons = [_lesson(raw) for raw in args.lesson]
        helped, missed = _rule_ids(args.helped), _rule_ids(args.missed)
    except ValueError as exc:
        print(f"harness: {exc}", file=sys.stderr)
        return 2
    if len(lessons) > MAX_LESSONS:
        print(f"harness: at most {MAX_LESSONS} lessons", file=sys.stderr)
        return 2
    free_text = [args.session or "", args.tool or "", args.task or "", args.waste or "", args.checks or "", args.handoff or ""]
    free_text += [f"{x['rule']} {x['evidence']}" for x in lessons]
    if any(ID_RE.search(value) for value in free_text):
        print("harness: possible patient or contact identifier in supplied notes", file=sys.stderr)
        return 2

    sid = args.session or "manual-" + secrets.token_hex(8)
    safe = f"{_safe_stem(sid)}-{hashlib.sha256(sid.encode('utf-8')).hexdigest()[:8]}"
    existing = [p for p in _files() if _load(p).get("session_id") == sid]
    path = existing[0] if existing else SESSIONS / f"{dt.date.today().isoformat()}_{safe}.json"
    if not existing and path.exists():
        raise ValueError("session filename collision, use a different session ID")
    previous = _load(path) if existing else {}

    def keep(new, old):
        return new if new is not None else previous.get(old)

    prior_q = previous.get("quality") if isinstance(previous.get("quality"), dict) else {}
    data = {
        "schema": 1, "session_id": sid, "date": previous.get("date") or dt.date.today().isoformat(),
        "tool": args.tool or previous.get("tool", "codex"), "task_type": keep(args.task_type, "task_type"),
        "task": keep(args.task, "task"), "outcome": keep(args.outcome, "outcome"),
        "quality": {"self_score": args.score if args.score is not None else prior_q.get("self_score"),
                    "user_score": prior_q.get("user_score"), "user_note": prior_q.get("user_note", ""),
                    "corrections": args.corrections if args.corrections is not None else prior_q.get("corrections"),
                    "rework": args.rework if args.rework is not None else prior_q.get("rework"),
                    "checks": args.checks if args.checks is not None else prior_q.get("checks")},
        "waste": keep(args.waste, "waste"), "lessons": lessons or previous.get("lessons", []),
        "rules_helped": helped or previous.get("rules_helped", []),
        "rules_missed": missed or previous.get("rules_missed", []),
        "handoff": keep(args.handoff, "handoff"),
    }
    if not all(data.get(key) for key in ("task", "task_type", "outcome")):
        print("harness: new notes require --task, --task-type and --outcome", file=sys.stderr)
        return 2
    if args.dry_run:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    SESSIONS.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"harness: recorded {path.relative_to(HARNESS.parent).as_posix()}")
    return 0


def cmd_rate(args) -> int:
    matches = [p for p in _files() if str(_load(p).get("session_id", "")).startswith(args.session)]
    if len(matches) != 1:
        print(f"harness: {len(matches)} sessions match {args.session!r}", file=sys.stderr)
        return 2
    if ID_RE.search(args.note or ""):
        print("harness: possible patient or contact identifier in note", file=sys.stderr)
        return 2
    data = _load(matches[0])
    data.pop("_path", None)
    data.pop("_new", None)
    data.pop("_error", None)
    data.setdefault("quality", {}).update(user_score=args.score, user_note=args.note)
    matches[0].write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"harness: rated {matches[0].name} {args.score}/5")
    return 0


def _mean(values):
    nums = [x for x in values if isinstance(x, (int, float))]
    return f"{statistics.mean(nums):.1f}" if nums else "-"


def status_summary() -> str:
    records = _all()
    valid = [r for r in records if "_error" not in r]
    done = sum(r.get("outcome") == "completed" for r in valid)
    scores = []
    for r in valid:
        q = r.get("quality") if isinstance(r.get("quality"), dict) else {}
        scores.append(q.get("user_score") if q.get("user_score") is not None else q.get("self_score"))
    pending = sum(bool(r.get("_new")) for r in valid)
    return ("Review due. " if pending >= 5 else "") + f"Sessions: {len(valid)}; completed: {done}; mean score: {_mean(scores)}; awaiting consolidation: {pending}."


def cmd_report(_args) -> int:
    print(status_summary())
    helped, missed = {}, {}
    for r in _all():
        if "_error" in r:
            print(f"Unreadable {r['_path'].name}: {r['_error']}")
            continue
        q = r.get("quality") or {}
        score = q.get("user_score") or q.get("self_score") or "-"
        print(f"{r.get('session_id')} {r.get('date', '?')} {r.get('task_type') or '?'} {r.get('outcome') or '?'} score={score} {r['_path'].name}")
        for rid in r.get("rules_helped") or []:
            helped[rid] = helped.get(rid, 0) + 1
        for rid in r.get("rules_missed") or []:
            missed[rid] = missed.get(rid, 0) + 1
        if r.get("handoff"):
            print(f"  handoff: {r['handoff']}")
    print("Rules: " + (", ".join(f"{rid} +{helped.get(rid, 0)}/-{missed.get(rid, 0)}" for rid in sorted(RULE_IDS)) or "none"))
    return 0


def cmd_consolidate(args) -> int:
    pending = [r for r in _all() if r.get("_new") and "_error" not in r]
    if not args.done:
        print(status_summary())
        if len(pending) >= 5:
            print(f"warning: {len(pending)} session notes await consolidation")
        for r in pending:
            lessons = r.get("lessons") if isinstance(r.get("lessons"), list) else []
            print(f"{r['_path'].name}: rules helped={','.join(r.get('rules_helped', [])) or '-'} missed={','.join(r.get('rules_missed', [])) or '-'}")
            for lesson in lessons:
                if isinstance(lesson, dict):
                    print(f"  lesson [{lesson.get('tag', '?')}]: {lesson.get('rule', '')} (evidence: {lesson.get('evidence') or '-'})")
            if r.get("handoff"):
                print(f"  handoff: {r['handoff']}")
        print("Review these notes, update the project playbook if needed, then rerun with --done.")
        return 0
    if not pending:
        print("harness: no sessions awaiting consolidation")
        return 0
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    if any((ARCHIVE / item["_path"].name).exists() for item in pending):
        raise ValueError("an archived note already has the same filename")
    for item in pending:
        shutil.move(str(item["_path"]), str(ARCHIVE / item["_path"].name))
    print(f"harness: consolidated {len(pending)} session notes")
    return 0


def add_commands(subparsers) -> None:
    retro = subparsers.add_parser("retro", help="record an explicit local session note")
    retro.add_argument("--session")
    retro.add_argument("--tool")
    retro.add_argument("--task-type", choices=TASK_TYPES)
    retro.add_argument("--task")
    retro.add_argument("--outcome", choices=OUTCOMES)
    retro.add_argument("--score", type=int, choices=range(1, 6))
    retro.add_argument("--corrections", type=int)
    retro.add_argument("--rework", type=int)
    retro.add_argument("--checks", help="verification performed, or none")
    retro.add_argument("--waste")
    retro.add_argument("--lesson", action="append", default=[], metavar="TAG | RULE | EVIDENCE")
    retro.add_argument("--helped", default="", help="AllieOS playbook rule IDs")
    retro.add_argument("--missed", default="", help="AllieOS playbook rule IDs")
    retro.add_argument("--handoff", help="next step or blocker for unfinished work")
    retro.add_argument("--dry-run", action="store_true")
    retro.set_defaults(func=cmd_retro)

    rate = subparsers.add_parser("rate", help="add a user score to a local session note")
    rate.add_argument("session")
    rate.add_argument("score", type=int, choices=range(1, 6))
    rate.add_argument("--note", default="")
    rate.set_defaults(func=cmd_rate)
    subparsers.add_parser("report", help="summarize local session notes").set_defaults(func=cmd_report)
    consolidate = subparsers.add_parser("consolidate", help="review or archive reviewed session notes")
    consolidate.add_argument("--done", action="store_true")
    consolidate.set_defaults(func=cmd_consolidate)


def validate_sessions() -> list[str]:
    errors = []
    for record in _all():
        name = record["_path"].name
        if "_error" in record:
            errors.append(f"{name}: unreadable JSON ({record['_error']})")
            continue
        if record.get("schema") != 1 or not all(
            isinstance(record.get(key), str) and record[key] for key in ("session_id", "date", "task")
        ):
            errors.append(f"{name}: missing or invalid session fields")
        if not isinstance(record.get("quality"), dict):
            errors.append(f"{name}: invalid quality record")
        for key, allowed in (("task_type", TASK_TYPES), ("outcome", OUTCOMES)):
            value = record.get(key)
            if value not in allowed:
                errors.append(f"{name}: invalid {key} {value!r}")
        quality = record.get("quality") if isinstance(record.get("quality"), dict) else {}
        for key in ("self_score", "user_score"):
            if quality.get(key) is not None and quality[key] not in range(1, 6):
                errors.append(f"{name}: quality.{key} must be 1-5")
        lessons = record.get("lessons") or []
        if not isinstance(lessons, list) or len(lessons) > MAX_LESSONS:
            errors.append(f"{name}: lessons must be a list of at most {MAX_LESSONS}")
            lessons = []
        else:
            for lesson in lessons:
                if not isinstance(lesson, dict) or lesson.get("tag") not in LESSON_TAGS or not lesson.get("rule"):
                    errors.append(f"{name}: lesson needs a valid tag and rule")
        for key in ("rules_helped", "rules_missed"):
            ids = record.get(key) or []
            if not isinstance(ids, list) or any(not isinstance(value, str) or value not in RULE_IDS for value in ids):
                errors.append(f"{name}: {key} contains an unknown rule ID")
        notes = [record.get(k) or "" for k in ("task", "waste", "handoff")]
        notes.extend([quality.get("checks") or "", quality.get("user_note") or ""])
        notes += [f"{x.get('rule', '')} {x.get('evidence', '')}" for x in lessons if isinstance(x, dict)]
        if any(ID_RE.search(str(value)) for value in notes):
            errors.append(f"{name}: possible patient or contact identifier")
    return errors
