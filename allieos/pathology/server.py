"""Small local web/API server for the AllieOS pathology workflow."""

from __future__ import annotations

import argparse
from html import escape
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import secrets
from pathlib import Path
import sqlite3
from typing import Any, Callable
from urllib.parse import parse_qs, quote, urlparse

from .access import Account, authenticate, issue, load_accounts
from .store import PathologyError, PathologyStore


MAX_REQUEST_BYTES = 1_048_576


def _viewer_url(template: str | None, slide: dict[str, Any]) -> str | None:
    if slide.get("image_uri"):
        return slide["image_uri"]
    if not template or not slide.get("study_instance_uid"):
        return None
    values = {
        key: quote(str(slide.get(key) or ""), safe="")
        for key in ("study_instance_uid", "series_instance_uid", "sop_instance_uid")
    }
    url = template.format(**values)
    return url if urlparse(url).scheme in {"http", "https"} else None


def _slide_link(template: str | None, slide: dict[str, Any]) -> str:
    url = _viewer_url(template, slide)
    if url:
        return f"<a href='{escape(url)}' rel='noreferrer'>Open image</a>"
    if slide.get("image_uri") or slide.get("sop_instance_uid"):
        return "Reference recorded; viewer link not configured"
    return "No image reference"


def _page(title: str, body: str) -> bytes:
    document = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{escape(title)} · AllieOS Pathology</title>
<style>
:root {{ color-scheme: light; font: 16px/1.45 system-ui, sans-serif; background:#f5f2ed; color:#292321 }}
body {{ margin:0 }} header {{ background:#5b1f2d; color:white; padding:1rem 5vw }}
main {{ max-width:1100px; margin:2rem auto; padding:0 1.2rem }}
.notice {{ border-left:4px solid #a56b35; background:#fff8e8; padding:.8rem 1rem; margin:1rem 0 }}
.card {{ background:white; border:1px solid #ddd2cb; border-radius:10px; padding:1rem; margin:.8rem 0 }}
table {{ width:100%; border-collapse:collapse; background:white }} th,td {{ text-align:left; padding:.65rem; border-bottom:1px solid #e4ddd8 }}
input,select,textarea,button {{ font:inherit; padding:.55rem; border:1px solid #9d918a; border-radius:6px }}
input[type=search] {{ width:min(38rem, 75vw) }} button {{ background:#5b1f2d; color:white; cursor:pointer }}
a {{ color:#176188 }} .muted {{ color:#586875 }} .pill {{ padding:.15rem .5rem; border-radius:1rem; background:#e7eef3 }}
label {{ display:block; margin:.7rem 0 .25rem }} textarea {{ width:min(100%, 62rem); min-height:5rem; box-sizing:border-box }}
@media print {{ header,.screen-only,button,form {{ display:none !important }} body,main {{ background:white; margin:0; max-width:none }} .card,table {{ box-shadow:none; break-inside:avoid }} }}
</style></head><body><header><strong>AllieOS Pathology</strong></header><main>
<div class="notice"><strong>Evaluation software:</strong> not validated for diagnostic use. Use synthetic data only.</div>
{body}</main></body></html>"""
    return document.encode("utf-8")


class PathologyHandler(BaseHTTPRequestHandler):
    server_version = "AllieOSPathology/0.1"
    store: PathologyStore
    viewer_template: str | None = None
    form_token: str
    accounts: dict[str, Account] | None = None
    account: Account | None = None

    def log_message(self, format: str, *args: Any) -> None:
        # Never put paths, queries, patient identifiers, or request bodies in logs.
        self.log_request(self.command, self.responses.get(getattr(self, "_last_status", 0), ("",))[0])

    def log_request(self, code: int | str = "-", size: int | str = "-") -> None:
        return

    def _send(self, status: HTTPStatus, body: bytes, content_type: str) -> None:
        self._last_status = int(status)
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: HTTPStatus, data: Any) -> None:
        self._send(status, json.dumps(data, indent=2).encode("utf-8"), "application/json; charset=utf-8")

    def _actor(self) -> str:
        return self.account.name if self.account else "local-evaluation-user"

    def _authorize(self) -> bool:
        if self.accounts is None:
            return True
        self.account = authenticate(self.headers.get("Authorization", ""), self.accounts)
        if not self.account:
            self.send_response(HTTPStatus.UNAUTHORIZED)
            self.send_header("WWW-Authenticate", 'Basic realm="AllieOS evaluation"')
            self.send_header("Content-Length", "0")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return False
        if self.command == "POST":
            path = urlparse(self.path).path
            reporting = path.startswith(("/api/reports/", "/cases/"))
            if self.account.role != ("reporter" if reporting else "registrar"):
                self._json(HTTPStatus.FORBIDDEN, {"error": "insufficient permissions"})
                return False
        return True

    def _body(self) -> dict[str, Any]:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as error:
            raise PathologyError("invalid content length") from error
        if length <= 0 or length > MAX_REQUEST_BYTES:
            raise PathologyError("request body is empty or too large")
        if self.headers.get("Content-Type", "").split(";", 1)[0] != "application/json":
            raise PathologyError("Content-Type must be application/json")
        try:
            value = json.loads(self.rfile.read(length))
        except json.JSONDecodeError as error:
            raise PathologyError("invalid JSON") from error
        if not isinstance(value, dict):
            raise PathologyError("JSON body must be an object")
        return value

    def _route_error(self, error: Exception) -> None:
        if isinstance(error, PathologyError):
            self._json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
        elif isinstance(error, ValueError):
            self._json(HTTPStatus.BAD_REQUEST, {"error": "invalid request value"})
        elif isinstance(error, sqlite3.IntegrityError):
            self._json(HTTPStatus.CONFLICT, {"error": "record conflicts with existing data or references"})
        else:
            self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "internal server error"})

    def do_GET(self) -> None:
        try:
            parsed = urlparse(self.path)
            if parsed.path == "/healthz":
                self._json(HTTPStatus.OK, {"status": "ok", "audit_chain_valid": self.store.verify_audit_chain()})
                return
            if not self._authorize():
                return
            if parsed.path == "/api/search":
                params = parse_qs(parsed.query)
                self._json(
                    HTTPStatus.OK,
                    self.store.search(
                        params.get("q", [""])[0],
                        doctor_id=params.get("doctor_id", [None])[0],
                        status=params.get("status", [None])[0],
                    ),
                )
                return
            if parsed.path.startswith("/api/patients/"):
                self._json(HTTPStatus.OK, self.store.get_patient(parsed.path.rsplit("/", 1)[-1]))
                return
            if parsed.path.startswith("/api/cases/"):
                data = self.store.get_case(parsed.path.rsplit("/", 1)[-1])
                for specimen in data["specimens"]:
                    for block in specimen["blocks"]:
                        for slide in block["slides"]:
                            slide["viewer_url"] = _viewer_url(self.viewer_template, slide)
                self._json(HTTPStatus.OK, data)
                return
            if parsed.path.startswith("/cases/"):
                self._case_page(parsed.path.rsplit("/", 1)[-1])
                return
            if parsed.path.startswith("/patients/"):
                self._patient_page(parsed.path.rsplit("/", 1)[-1])
                return
            if parsed.path == "/":
                params = parse_qs(parsed.query)
                self._search_page(params.get("q", [""])[0], params.get("status", [""])[0])
                return
            self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})
        except Exception as error:
            self._route_error(error)

    def do_POST(self) -> None:
        if not self._authorize():
            return
        html_path = urlparse(self.path).path
        if html_path == "/intake" or (html_path.startswith("/cases/") and html_path.endswith("/report")):
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > MAX_REQUEST_BYTES:
                    raise PathologyError("request body is empty or too large")
                if self.headers.get("Content-Type", "").split(";", 1)[0] != "application/x-www-form-urlencoded":
                    raise PathologyError("report form must use URL-encoded form data")
                origin = self.headers.get("Origin")
                referer = self.headers.get("Referer")
                expected_host = self.headers.get("Host", "")
                if origin and urlparse(origin).netloc != expected_host:
                    raise PathologyError("cross-origin report form rejected")
                if referer and urlparse(referer).netloc != expected_host:
                    raise PathologyError("cross-origin report form rejected")
                if self.headers.get("Sec-Fetch-Site") not in (None, "same-origin", "none"):
                    raise PathologyError("cross-origin report form rejected")
                fields = parse_qs(self.rfile.read(length).decode("utf-8"), keep_blank_values=True)
                value = lambda key: fields.get(key, [""])[0]
                if not secrets.compare_digest(value("form_token").encode(), self.form_token.encode()):
                    raise PathologyError("reload the case before submitting this form")
                if html_path == "/intake":
                    self._register({key: values[0] for key, values in fields.items()})
                    return
                case_id = html_path.split("/")[2]
                current = self.store.get_case(case_id)
                actor_id = current.get("assigned_doctor_id")
                if self.account and actor_id != self.account.doctor_id:
                    raise PathologyError("case assigned to a different doctor")
                if not actor_id or value("author_id") != actor_id:
                    raise PathologyError("the assigned doctor changed; reload the case")
                if value("operation") not in {"draft", "sign", "amend"}:
                    raise PathologyError("unknown report action")
                expected = int(value("expected_version"))
                if value("operation") == "sign":
                    self.store.sign_report(case_id, actor_id, expected_version=expected, actor=self._actor())
                elif value("operation") == "amend":
                    self.store.amend_report(case_id, actor_id, value("diagnosis"), value("change_reason"), microscopic_description=value("microscopic_description"), comment=value("comment"), expected_version=expected, actor=self._actor())
                else:
                    self.store.save_report_draft(case_id, actor_id, value("diagnosis"), microscopic_description=value("microscopic_description"), comment=value("comment"), expected_version=expected, actor=self._actor())
                self.send_response(HTTPStatus.SEE_OTHER)
                self.send_header("Location", f"/cases/{quote(case_id)}")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
            except Exception as error:
                self._route_error(error)
            return
        routes: dict[str, Callable[[dict[str, Any], str], Any]] = {
            "/api/patients": lambda b, a: {
                "id": self.store.create_patient(
                    b.get("mrn"), b.get("display_name"), date_of_birth=b.get("date_of_birth"),
                    sex=b.get("sex"), metadata=b.get("metadata"), actor=a
                )
            },
            "/api/doctors": lambda b, a: {
                "id": self.store.create_doctor(
                    b.get("display_name"), external_id=b.get("external_id"), email=b.get("email"), actor=a
                )
            },
            "/api/cases": lambda b, a: {
                "id": self.store.create_case(
                    b.get("accession_number"), b.get("patient_id"), assigned_doctor_id=b.get("assigned_doctor_id"),
                    referring_doctor=b.get("referring_doctor"), organ=b.get("organ"),
                    clinical_history=b.get("clinical_history"), actor=a
                )
            },
            "/api/specimens": lambda b, a: {
                "id": self.store.add_specimen(
                    b.get("case_id"), b.get("label"), site=b.get("site"), procedure=b.get("procedure"), actor=a
                )
            },
            "/api/blocks": lambda b, a: {
                "id": self.store.add_block(b.get("specimen_id"), b.get("label"), actor=a)
            },
            "/api/slides": lambda b, a: {
                "id": self.store.add_slide(
                    b.get("block_id"), b.get("label"), stain=b.get("stain"), image_uri=b.get("image_uri"),
                    study_instance_uid=b.get("study_instance_uid"), series_instance_uid=b.get("series_instance_uid"),
                    sop_instance_uid=b.get("sop_instance_uid"), actor=a
                )
            },
            "/api/reports/draft": lambda b, a: dict(
                zip(
                    ("report_id", "version"),
                    self.store.save_report_draft(
                        b.get("case_id"), b.get("author_id"), b.get("diagnosis"),
                        microscopic_description=b.get("microscopic_description", ""),
                        comment=b.get("comment", ""), expected_version=b.get("expected_version"), actor=a
                    ),
                )
            ),
            "/api/reports/sign": lambda b, a: {
                "version": self.store.sign_report(b.get("case_id"), b.get("doctor_id"), expected_version=b.get("expected_version"), actor=a)
            },
            "/api/reports/amend": lambda b, a: {
                "version": self.store.amend_report(
                    b.get("case_id"), b.get("author_id"), b.get("diagnosis"), b.get("change_reason"),
                    microscopic_description=b.get("microscopic_description", ""),
                    comment=b.get("comment", ""), expected_version=b.get("expected_version"), actor=a
                )
            },
        }
        try:
            handler = routes.get(urlparse(self.path).path)
            if not handler:
                self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})
                return
            body = self._body()
            if self.account and self.account.role == "reporter":
                key = "doctor_id" if urlparse(self.path).path.endswith("/sign") else "author_id"
                if body.get(key) != self.account.doctor_id:
                    self._json(HTTPStatus.FORBIDDEN, {"error": "doctor identity mismatch"})
                    return
            self._json(HTTPStatus.CREATED, handler(body, self._actor()))
        except Exception as error:
            self._route_error(error)

    def _register(self, fields: dict[str, str]) -> None:
        action = fields.get("operation")
        target = "/"
        if action == "doctor":
            self.store.create_doctor(fields.get("display_name", ""), actor=self._actor())
        elif action == "patient":
            self.store.create_patient(fields.get("mrn", ""), fields.get("display_name", ""), actor=self._actor())
        elif action == "case":
            if not fields.get("doctor"):
                raise PathologyError("choose an assigned doctor")
            case = self.store.create_case(
                fields.get("accession", ""), fields.get("patient", ""),
                assigned_doctor_id=fields["doctor"], organ=fields.get("organ"), actor=self._actor(),
            )
            target = f"/cases/{case}"
        else:
            raise PathologyError("unknown registration action")
        self.send_response(HTTPStatus.SEE_OTHER)
        self.send_header("Location", target)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def _intake_form(self) -> str:
        if self.account and self.account.role != "registrar":
            return ""
        doctors, patients = self.store.intake_options()
        doctor_options = "".join(
            f'<option value="{row["id"]}">{escape(row["display_name"])} ({row["id"][:8]})</option>'
            for row in doctors
        )
        patient_options = "".join(
            f'<option value="{row["id"]}">{escape(row["mrn"])} / {escape(row["display_name"])}</option>'
            for row in patients
        )
        token = f'<input type="hidden" name="form_token" value="{self.form_token}">'
        return f"""<details class="card screen-only"><summary>Register a synthetic patient, doctor or case</summary>
<form method="post" action="/intake">{token}
<label>Doctor name <input name="display_name" required></label>
<button name="operation" value="doctor">Add doctor</button></form>
<form method="post" action="/intake">{token}
<label>Patient name <input name="display_name" required></label>
<label>MRN <input name="mrn" required></label>
<button name="operation" value="patient">Add patient</button></form>
<form method="post" action="/intake">{token}
<label>Patient (100 most recent) <select name="patient" required><option value="">Select patient</option>{patient_options}</select></label>
<label>Assigned doctor <select name="doctor" required><option value="">Select doctor</option>{doctor_options}</select></label>
<label>Accession <input name="accession" required></label>
<label>Organ <input name="organ"></label>
<button name="operation" value="case">Create case</button></form></details>"""

    def _search_page(self, query: str, status: str = "") -> None:
        rows = self.store.search(query, status=status or None)
        result_rows = "".join(
            f"<tr><td><a href='/cases/{escape(row['case_id'])}'>{escape(row['accession_number'])}</a></td>"
            f"<td>{escape(row['mrn'])}</td><td><a href='/patients/{escape(row['patient_id'])}'>{escape(row['display_name'])}</a></td>"
            f"<td>{escape(row.get('doctor_name') or 'Unassigned')}</td>"
            f"<td><span class='pill'>{escape(row['status'])}</span></td>"
            f"<td>{escape(row.get('diagnosis') or '')}</td></tr>"
            for row in rows
        )
        body = f"""<h1>Case worklist</h1>{self._intake_form()}
<form method="get"><label for="q">Search patient metadata, accession, doctor, organ, or diagnosis</label><br>
<input id="q" name="q" type="search" value="{escape(query)}" autocomplete="off">
<label for="status">Worklist status</label><select name="status" id="status">
{''.join(f'<option value="{s}"{" selected" if status == s else ""}>{s.replace("_", " ").title() or "All statuses"}</option>' for s in ("", "draft", "in_review", "final", "amended"))}</select>
<button type="submit">Search worklist</button></form>
<p class="muted">{len(rows)} result(s)</p>
<table><thead><tr><th>Accession</th><th>MRN</th><th>Patient</th><th>Doctor</th><th>Status</th><th>Diagnosis</th></tr></thead>
<tbody>{result_rows}</tbody></table>"""
        self._send(HTTPStatus.OK, _page("Case worklist", body), "text/html; charset=utf-8")

    def _patient_page(self, patient_id: str) -> None:
        patient = self.store.get_patient(patient_id)
        case_cards = []
        for case in patient["cases"]:
            slide_rows = []
            for slide in case["slides"]:
                action = _slide_link(self.viewer_template, slide)
                slide_rows.append(
                    f"<tr><td>{escape(slide['specimen_label'])}</td><td>{escape(slide['block_label'])}</td>"
                    f"<td>{escape(slide['label'])}</td><td>{escape(slide.get('stain') or '')}</td><td>{action}</td></tr>"
                )
            case_cards.append(
                f"<div class='card'><h2><a href='/cases/{escape(case['id'])}'>{escape(case['accession_number'])}</a></h2>"
                f"<p>{escape(case.get('organ') or 'Organ not recorded')} · "
                f"{escape(case.get('assigned_doctor_name') or 'Unassigned')} · "
                f"<span class='pill'>{escape(case['status'])}</span></p>"
                f"<p><strong>Diagnosis:</strong> {escape(case.get('current_diagnosis') or 'Not reported')}</p>"
                f"<table><thead><tr><th>Specimen</th><th>Block</th><th>Slide</th><th>Stain</th><th>Image</th></tr></thead>"
                f"<tbody>{''.join(slide_rows)}</tbody></table></div>"
            )
        body = (
            f"<p><a href='/'>← Search</a></p><h1>{escape(patient['display_name'])}</h1>"
            f"<p>MRN {escape(patient['mrn'])}</p><h2>Pathology history and slides</h2>"
            f"{''.join(case_cards) or '<p>No pathology cases.</p>'}"
        )
        self._send(HTTPStatus.OK, _page(patient["display_name"], body), "text/html; charset=utf-8")

    def _case_page(self, case_id: str) -> None:
        data = self.store.get_case(case_id)
        slides = []
        for specimen in data["specimens"]:
            for block in specimen["blocks"]:
                for slide in block["slides"]:
                    action = _slide_link(self.viewer_template, slide)
                    slides.append(
                        f"<tr><td>{escape(specimen['label'])}</td><td>{escape(block['label'])}</td>"
                        f"<td>{escape(slide['label'])}</td><td>{escape(slide.get('stain') or '')}</td><td>{action}</td></tr>"
                    )
        versions = []
        if data["report"]:
            for index, version in enumerate(data["report"]["versions"]):
                changes = ""
                if index + 1 < len(data["report"]["versions"]):
                    previous = data["report"]["versions"][index + 1]
                    differences = "".join(
                        f"<tr><th>{field.replace('_', ' ').title()}</th><td>{escape(previous[field] or '')}</td>"
                        f"<td>{escape(version[field] or '')}</td></tr>"
                        for field in ("diagnosis", "microscopic_description", "comment")
                        if previous[field] != version[field]
                    )
                    changes = (
                        f"<details class='screen-only'><summary>Compare with version {previous['version']}</summary>"
                        f"<table><tr><th>Field</th><th>Previous</th><th>This version</th></tr>{differences}</table></details>"
                        if differences else "<p class='muted'>Report text unchanged.</p>"
                    )
                versions.append(
                    f"<div class='card'><strong>Version {version['version']} · {escape(version['state'])}</strong> "
                    f"<span class='muted'>by {escape(version['author_name'])} at {escape(version['created_at'])}</span>"
                    f"<h3>Diagnosis</h3><p>{escape(version['diagnosis'])}</p>"
                    f"<h3>Microscopy</h3><p>{escape(version['microscopic_description'])}</p>"
                    f"{('<p><strong>Comment:</strong> ' + escape(version['comment']) + '</p>') if version['comment'] else ''}"
                    f"{('<p><strong>Reason:</strong> ' + escape(version['change_reason']) + '</p>') if version['change_reason'] else ''}{changes}</div>"
                )
        body = f"""<p><a href="/">← Search</a></p><h1>{escape(data['accession_number'])}</h1>
<div class="card"><strong>{escape(data['patient_name'])}</strong> · MRN {escape(data['mrn'])}<br>
{escape(data.get('organ') or 'Organ not recorded')} · {escape(data.get('assigned_doctor_name') or 'Unassigned')} ·
<span class="pill">{escape(data['status'])}</span></div>
<h2>Slides</h2><table><thead><tr><th>Specimen</th><th>Block</th><th>Slide</th><th>Stain</th><th>Image link status</th></tr></thead>
<tbody>{''.join(slides) or '<tr><td colspan="5">No slides recorded.</td></tr>'}</tbody></table>
<div class="screen-only"><p>Print case or save as PDF with Ctrl+P. Only saved versions appear in print.</p>
<h2>Report workspace</h2>{self._report_form(data)}</div>
<h2>Report history</h2>{''.join(versions) or '<p>No report drafted.</p>'}"""
        self._send(HTTPStatus.OK, _page(data["accession_number"], body), "text/html; charset=utf-8")

    def _report_form(self, data: dict[str, Any]) -> str:
        if self.account and (self.account.role != "reporter" or self.account.doctor_id != data.get("assigned_doctor_id")):
            return "<p>Read-only view for this account.</p>"
        if not data.get("assigned_doctor_id"):
            return "<p>Report editing requires an assigned doctor.</p>"
        report = data["report"]
        latest = report["versions"][0] if report else {}
        version = report["current_version"] if report else 0
        doctor_id = escape(data.get("assigned_doctor_id") or "", quote=True)
        action = "amend" if report and report["status"] in {"signed", "amended"} else "draft"
        button = "Save amendment" if action == "amend" else "Save draft"
        diagnosis = escape(latest.get("diagnosis") or "")
        microscopy = escape(latest.get("microscopic_description") or "")
        comment = escape(latest.get("comment") or "")
        reason = '<label>Amendment reason<textarea name="change_reason" required></textarea></label>' if action == "amend" else ""
        sign = "" if action == "amend" or not version else f'<form class="card" method="post" action="/cases/{escape(data["id"])}/report"><input type="hidden" name="form_token" value="{self.form_token}"><input type="hidden" name="expected_version" value="{version}"><input type="hidden" name="author_id" value="{doctor_id}"><p>Sign the saved draft at version {version}.</p><button name="operation" value="sign">Sign out saved draft</button></form>'
        return f"""<form class="card" method="post" action="/cases/{escape(data['id'])}/report">
<input type="hidden" name="form_token" value="{self.form_token}"><input type="hidden" name="expected_version" value="{version}"><input type="hidden" name="author_id" value="{doctor_id}">
<p>Editing from version {version}. Saving creates an immutable version.</p>
<label>Diagnosis<textarea name="diagnosis" required>{diagnosis}</textarea></label>
<label>Microscopic description<textarea name="microscopic_description">{microscopy}</textarea></label>
<label>Comment<textarea name="comment">{comment}</textarea></label>{reason}
<button name="operation" value="{action}">{button}</button></form>{sign}"""


def build_handler(store: PathologyStore, viewer_template: str | None = None, accounts: dict[str, Account] | None = None) -> type[PathologyHandler]:
    class ConfiguredHandler(PathologyHandler):
        pass

    ConfiguredHandler.accounts = accounts
    ConfiguredHandler.form_token = secrets.token_urlsafe(32)
    ConfiguredHandler.store = store
    ConfiguredHandler.viewer_template = viewer_template
    return ConfiguredHandler


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="allie-pathology", description="Run the AllieOS pathology workflow service")
    parser.add_argument("--database", type=Path, default=Path("pathology.db"))
    parser.add_argument("--host", default="127.0.0.1", help="listen address; use a protected reverse proxy for remote access")
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument(
        "--viewer-url-template",
        help="viewer deep-link template with {study_instance_uid}, {series_instance_uid}, and {sop_instance_uid}",
    )
    parser.add_argument("--accounts", type=Path, help="require local evaluation accounts from this directory")
    parser.add_argument("--issue-account", nargs=2, metavar=("NAME", "ROLE"))
    parser.add_argument("--doctor-id", help="doctor record for a reporter account")
    parser.add_argument("--demo", action="store_true", help="create a fresh synthetic case database")
    parser.add_argument("--initialize-only", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.issue_account:
        if not args.accounts:
            raise SystemExit("--issue-account requires --accounts")
        try:
            print(issue(args.accounts, *args.issue_account, args.doctor_id))
        except (OSError, ValueError) as error:
            raise SystemExit(str(error)) from error
        return 0
    accounts = load_accounts(args.accounts) if args.accounts is not None else None
    if args.demo:
        args.database.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        args.database.touch(mode=0o600, exist_ok=False)
    store = PathologyStore(args.database)
    store.initialize()
    if args.demo:
        doctor = store.create_doctor("Demo Pathologist", actor="demo")
        print(f"Synthetic doctor ID: {doctor}")
        for number in range(1, 4):
            patient = store.create_patient(f"DEMO-{number}", f"Synthetic Patient {number}", actor="demo")
            case = store.create_case(f"TRAINING-{number}", patient, assigned_doctor_id=doctor, actor="demo")
            specimen = store.add_specimen(case, "A", actor="demo")
            block = store.add_block(specimen, "A1", actor="demo")
            store.add_slide(block, "A1-1", stain="H&E", sop_instance_uid=f"2.25.{number}", actor="demo")
            if number > 1:
                store.save_report_draft(case, doctor, "Synthetic training example", expected_version=0, actor="demo")
            if number == 3:
                store.sign_report(case, doctor, expected_version=1, actor="demo")
    if args.initialize_only:
        print(f"Initialized {args.database}")
        return 0
    if args.host not in {"127.0.0.1", "localhost", "::1"}:
        raise SystemExit("Refusing direct remote binding; place the service behind an authenticated reverse proxy")
    server = ThreadingHTTPServer((args.host, args.port), build_handler(store, args.viewer_url_template, accounts))
    print(f"AllieOS Pathology evaluation service: http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
