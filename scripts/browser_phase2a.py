"""Visible, local-only acceptance run against a fresh test schema. Run from repository root."""

import hashlib
import json
import os
import re
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from app.main import create_app
from playwright.sync_api import expect, sync_playwright
from sqlalchemy.engine import make_url

from core.configuration.settings import Settings
from scripts.verify_phase2a import isolated_database

web = "http://127.0.0.1:5177"
api = "http://127.0.0.1:8127"
assets = Path("docs/handbooks/assets/phase_2a")
assets.mkdir(parents=True, exist_ok=True)
sizes = [(1440, 900), (1366, 768), (768, 1024), (390, 844)]


def workflow(browser, settings):
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.set_default_timeout(8000)
    errors = []
    failures = []
    intentional = []
    page.on("pageerror", lambda err: errors.append(str(err)[:140]))
    page.on("console", lambda msg: errors.append(msg.text[:140]) if msg.type == "error" else None)
    page.on("requestfailed", lambda r: failures.append((r.url, r.failure)))

    def response(r):
        if r.status >= 400:
            if r.status in (409, 503):
                intentional.append((r.status, r.request.method, r.url.split("?")[0]))
            else:
                failures.append((r.url, r.status))

    page.on("response", response)

    def check():
        page.wait_for_timeout(180)
        assert page.evaluate(
            "document.documentElement.scrollWidth<=innerWidth && document.body.scrollWidth<=innerWidth"
        ), page.url

    def shot(name):
        check()
        page.screenshot(path=assets / (name + ".png"))

    def go(path):
        page.goto(web + path, wait_until="networkidle")
        check()

    def btn(name):
        page.get_by_role("button", name=name, exact=True).click()

    def tab(name):
        page.get_by_role("navigation", name="Investigation sections").get_by_role(
            "button", name=re.compile("^" + name)
        ).click()

    def field(name, value):
        page.get_by_label(name, exact=True).fill(value)

    def see(text):
        expect(page.get_by_text(text, exact=False).first).to_be_visible(timeout=9000)

    def home():
        page.evaluate("scrollTo(0,0)")

    sample = browser.new_page()
    sample.set_content("<h1>Fictional highway survey</h1><p>Teaching specimen | Segment F-04 | Plot 18/A</p>")
    raw = sample.pdf()
    sample.close()
    go("/")
    see("Total investigations")
    page.get_by_role("link", name="Investigations", exact=True).click()
    page.get_by_role("link", name="New Investigation").click()
    title = "Highway widening · Fictional corridor F-04"
    field("Investigation title", title)
    field(
        "Purpose",
        "Prepare a teaching case for a hypothetical highway widening. Collect records for two parcels before manual review.",
    )
    page.get_by_label("Priority").select_option("HIGH")
    shot("01_details")
    btn("Continue")
    field("State", "Tamil Nadu")
    field("District", "Chengalpattu")
    field("Village", "Demo village")
    field("Parcel reference 1", "18/A")
    btn("+ Add another parcel")
    field("Parcel reference 2", "18/B")
    shot("02_parcels")
    btn("Continue")
    shot("03_review")
    btn("Create investigation")
    see("Document readiness")
    case_url = page.url
    case_path = case_url.removeprefix(web)
    number = page.get_by_text(re.compile(r"^BS-\d{4}-\d{6}$")).inner_text()
    page.reload(wait_until="networkidle")
    see(number)
    initial = page.locator("progress").get_attribute("value")
    btn("Edit")
    field("Investigation title", title + " · Review")
    btn("Save changes")
    see(title + " · Review")
    tab("Notes")
    field("New note", "Check the survey sketch against both parcel references before review.")
    page.get_by_label("Note category").select_option("observation")
    btn("Add note")
    see("Note saved.")
    shot("04_notes")
    tab("Documents")

    def upload():
        if not page.get_by_label("Select file").is_visible():
            page.get_by_text("Single file upload", exact=True).click()
        page.get_by_label("Document category").select_option("survey_record")
        page.get_by_label("Select file").set_input_files(
            {"name": "Survey-F04.pdf", "mimeType": "application/pdf", "buffer": raw}
        )
        btn("Upload document")

    upload()
    see("Upload validated and saved.")
    see(hashlib.sha256(raw).hexdigest())
    shot("05_upload")
    btn("Preview & versions")
    btn("Preview v1")
    expect(page.get_by_alt_text("Document preview")).to_be_visible()
    page.wait_for_function("document.querySelector('img[alt=\"Document preview\"]').naturalWidth>0")
    btn("Preview & versions")
    upload()
    see("An identical document")
    shot("06_duplicate")
    page.get_by_label("Select file").set_input_files([])
    tab("Overview")
    assert int(page.locator("progress").get_attribute("value")) > int(initial)
    home()
    shot("07_workspace")
    tab("Activity")
    see("Document uploaded")
    shot("08_activity")
    go("/cases")
    field("Search", "corridor")
    page.get_by_role("combobox", name="Priority", exact=True).select_option("HIGH")
    field("State", "Tamil Nadu")
    page.get_by_role("combobox", name="Status", exact=True).select_option("COLLECTING_DOCUMENTS")
    see(number)
    shot("09_results")
    page.get_by_role("link", name=title + " · Review").click()
    btn("Archive")
    field("Archive reason", "Demonstration complete")
    btn("Confirm archive")
    see("Investigation archived.")
    shot("10_archive")
    btn("Restore")
    see("Investigation restored.")
    btn("Edit")
    field("Investigation title", title + " · Concurrent edit")
    url = api + "/api/v1" + case_path
    version = page.request.get(url).json()["version"]
    assert page.request.patch(url, data={"expected_version": version, "priority": "URGENT"}).ok
    btn("Save changes")
    see("Version conflict")
    shot("11_conflict")
    page.on("dialog", lambda d: d.accept())
    btn("Reload latest")
    see("Urgent priority")
    go("/")
    see(number)
    shot("12_dashboard")
    go("/cases")
    original = settings.DATABASE_URL
    settings.DATABASE_URL = make_url(original).set(port=59999).render_as_string(hide_password=False)
    field("Search", "failure")
    see("PostgreSQL database is unavailable")
    assert page.request.post(api + "/api/v1/cases", data={"title": "Failure demo"}).status == 503
    shot("13_offline")
    settings.DATABASE_URL = original
    btn("Retry")
    see("No matching investigations")
    btn("Clear")
    see(number)
    go("/research/dataset")
    btn("Tamil Nadu (5)")
    shot("14_explorer")
    btn("Create Research Sandbox Investigation")
    see("Synthetic Research Case")
    research = page.url.removeprefix(web)
    tab("Documents")
    expect(page.locator("main article")).to_have_count(5)
    actual = page.request.get(api + "/api/v1" + research + "/documents").json()
    source = json.loads(Path(settings.DATASET_MANIFEST_PATH).read_text("utf8"))["documents"]
    expected = {d["document_id"]: d["checksum_sha256"] for d in source if d["case_id"] == "CASE-TN-001"}
    assert {
        d["latest_version"]["preprocessing_metadata"]["source_dataset_document_id"]: d["latest_version"][
            "checksum_sha256"
        ]
        for d in actual
    } == expected
    payload = json.dumps(actual) + page.request.get(api + "/api/v1" + research + "/summary").text()
    assert not any(
        x in payload
        for x in (
            "candidate_discrepancies",
            "expected_owner",
            "annotation_status",
            "ground_truth_status",
            "expected_reasoning",
        )
    )
    assert not any(d["notes"] and d["notes"] in payload for d in source)
    assert page.request.get(api + "/api/v1/cases/statistics").json()["total_investigations"] == 1
    shot("15_sandbox")
    for w, h in sizes:
        page.set_viewport_size({"width": w, "height": h})
        for path in [
            "/",
            "/cases",
            "/cases/new",
            case_path,
            case_path + "?tab=Documents",
            "/research/dataset",
            "/research/annotations",
            "/research/integrity",
            "/system/status",
            "/system/settings",
        ]:
            go(path)
            expect(page.locator("main h1").first).to_be_visible()
            assert not page.locator("main [role=alert]").count(), path
            if path == case_path:
                see(number)
                shot("workspace_" + str(w))
            if path == "/cases" and w == 390:
                shot("mobile_list")
            if path == "/research/dataset":
                expect(page.locator("main img").first).to_be_visible()
            if w < 1024 and path == "/":
                btn("Open navigation menu")
                page.get_by_role("dialog").get_by_role("link", name="Investigations", exact=True).click()
                see(number)
        print(w, h, "PASS", flush=True)
    print("HTTP", intentional, "Console", errors, "Network", failures, flush=True)
    assert [x[0] for x in intentional] == [409, 409, 503]
    assert len(errors) <= 3 and all(
        "Failed to load resource" in e and ("409" in e or "503" in e) for e in errors
    )
    assert not failures
    print("Phase 2A workflow PASS", number, flush=True)


if __name__ == "__main__":
    for port in (8127, 5177, 59999):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", port))
    with isolated_database() as url, tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        settings = Settings(
            DATABASE_URL=url,
            LOCAL_STORAGE_PATH=tmp,
            RESEARCH_MODE_ENABLED=True,
            FRONTEND_ORIGIN=web,
            APP_LOG_LEVEL="ERROR",
        )
        server = uvicorn.Server(
            uvicorn.Config(
                create_app(settings), host="127.0.0.1", port=8127, access_log=False, log_level="error"
            )
        )
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        vite = subprocess.Popen(
            ["node", "node_modules/vite/bin/vite.js", "--port", "5177", "--strictPort"],
            cwd="apps/web",
            env={**os.environ, "VITE_API_BASE_URL": api},
        )
        try:
            time.sleep(2)
            assert server.started and vite.poll() is None
            with pw.chromium.launch(channel="chrome", headless=False) as browser:
                workflow(browser, settings)
        finally:
            vite.terminate()
            vite.wait()
            server.should_exit = True
            thread.join(10)
