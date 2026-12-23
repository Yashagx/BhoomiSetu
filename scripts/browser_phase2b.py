"""Visible, local-only acceptance run against a fresh test schema. Run from repository root."""

import os
import re
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import patch

import uvicorn
from app.main import create_app
from playwright.sync_api import expect, sync_playwright

from adapters.providers.storage.local import LocalStorageProvider
from core.configuration.settings import Settings
from scripts.verify_phase2a import isolated_database

web = "http://127.0.0.1:5177"
api = "http://127.0.0.1:8127"
assets = Path("docs/handbooks/assets/phase_2b")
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
        page.wait_for_load_state("networkidle")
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

    page.on(
        "request",
        lambda r: failures.append("nonlocal") if not r.url.startswith((web, api, "data:", "blob:")) else None,
    )
    sample = browser.new_page(viewport={"width": 860, "height": 660})

    def specimen(title, extent, code):
        return f"""<section style="width:760px;margin:auto;padding:32px;background:#f9f7ee;color:#173249;font:20px Georgia;break-after:page">
        <div style="border:2px solid #25555b;padding:35px;height:506px">
        <div style="font:600 15px Arial;color:#167168;letter-spacing:2px">FICTIONAL RECORD &nbsp; / &nbsp; RESEARCH ONLY</div>
        <h1 style="font-size:40px">{title}</h1>
        <p>Teaching corridor F-04 &nbsp; · &nbsp; File {code}</p>
        <hr><p>Locality &nbsp; &nbsp; &nbsp; &nbsp; &nbsp; Demo village</p>
        <p>Parcel &nbsp; &nbsp; &nbsp; &nbsp; &nbsp; &nbsp; &nbsp; 18/A</p><p style="background:#e2ece6;padding:16px"><b>Recorded area &nbsp; &nbsp; {extent} ha</b></p><hr>
        <p>Prepared for manual inspection in a classroom exercise.</p>
        <p style="color:#157268">Synthetic specimen · No legal effect</p></div></section>"""

    def image_data(title, area, code):
        sample.set_content(specimen(title, area, code))
        return sample.screenshot()

    def image_file(name, data):
        return {"name": name, "mimeType": "image/png", "buffer": data}

    a = image_data("Parcel register", "0.84", "A1")
    b = image_data("Tax receipt", "0.84", "A2")
    extra = image_data("Supporting sketch", "0.82", "A3")
    updated = image_data("Parcel register · Revised", "0.84", "A4")
    sample.set_content(specimen("Survey schedule", "0.82", "B1") + specimen("Survey annexure", "0.82", "B2"))
    pdf = sample.pdf(width="870px", height="700px", print_background=True)
    sample.close()
    go("/cases/new")
    field("Investigation title", "Corridor F-04 · Fictional highway widening")
    field("Purpose", "Review two reported areas for a teaching exercise.")
    btn("Continue")
    field("State", "Tamil Nadu")
    field("District", "Chengalpattu")
    field("Parcel reference 1", "18/A")
    btn("Continue")
    btn("Create investigation")
    see("Document readiness")
    case_path = page.url.removeprefix(web)
    case_api = api + "/api/v1" + case_path
    tab("Documents")
    see("active slots available")
    files = [
        image_file("Parcel register.png", a),
        {"name": "Survey.pdf", "mimeType": "application/pdf", "buffer": pdf},
        image_file("Receipt.png", b),
        image_file("Copy.png", a),
        image_file("Damaged.png", b"invalid bytes"),
    ]
    picker = page.get_by_label("Choose multiple files")
    picker.set_input_files(files)
    see("Upload 5 files")
    page.locator("main").get_by_text("Upload queue", exact=True).scroll_into_view_if_needed()
    shot("01_selection")
    page.get_by_label("Category for all files").select_option("ownership_record")
    page.get_by_label("Category for Survey.pdf").select_option("survey_record")
    page.get_by_label("Category for Receipt.png").select_option("tax_receipt")
    shot("02_review")
    btn("Upload 5 files")
    see("3 successful · 1 duplicate · 1 rejected")
    shot("03_partial")
    see("An identical document")
    assert len(page.request.get(case_api + "/documents").json()) == 3
    btn("Clear queue")
    # A real browser DataTransfer with locally generated specimen bytes.
    page.get_by_text("Choose files or drop them here").evaluate(
        """(el,bytes)=>{const data=new DataTransfer(); data.items.add(new File([new Uint8Array(bytes)],"Sketch.png",{type:"image/png"})); el.dispatchEvent(new DragEvent("drop",{dataTransfer:data,bubbles:true,cancelable:true}))}""",
        list(extra),
    )
    see("Upload 1 file")
    with patch.object(LocalStorageProvider, "put_bytes", side_effect=OSError("fixture disk failure")):
        btn("Upload 1 file")
        see("Storage unavailable")
        shot("04_retry")
    page.reload(wait_until="networkidle")
    page.get_by_text("Recent batches", exact=False).click()
    page.get_by_role("button", name=re.compile("1 Failed")).click()
    page.get_by_label("Reselect original").set_input_files(image_file("Sketch.png", extra))
    btn("Retry")
    see("1 successful")
    docs = page.request.get(case_api + "/documents").json()
    assert len(docs) == 4
    assert len({d["latest_version"]["checksum_sha256"] for d in docs}) == 4

    def byname(name):
        return next(d for d in docs if d["original_filename"] == name)

    parcel = byname("Parcel register.png")
    survey = byname("Survey.pdf")
    page.get_by_role("link", name="Open Document Library").click()
    see("4 documents")
    page.wait_for_function(
        "Array.from(document.querySelectorAll('article img')).filter(i=>i.naturalWidth>0).length>=3"
    )
    home()
    shot("05_library")
    go("/documents")
    see("4 documents")
    shot("05_global")
    field("Search documents", "Survey")
    page.get_by_label("File format").select_option("application/pdf")
    see("1 document")
    btn("Table view")
    shot("06_table")
    btn("Reset filters")
    see("4 documents")
    page.get_by_role("link", name="Parcel register.png", exact=True).click()
    see("Document viewer")

    def loaded(name="Left"):
        page.wait_for_function(
            """name=>document.querySelector('img[alt^="'+name+' page"]')?.naturalWidth>0""", arg=name
        )

    loaded()
    btn("Zoom in")
    btn("Rotate right")
    btn("Rotate left")
    btn("Reset view")
    btn("Next document")
    loaded()
    btn("Previous document")
    loaded()
    shot("07_image")
    page.get_by_label("Left document").select_option(survey["id"])
    btn("Next page")
    see("Page 2 of 2")
    loaded()
    shot("08_pdf")
    btn("Compare")
    page.get_by_label("Right document").select_option(parcel["id"])
    loaded("Right")
    page.get_by_label("Link zoom").check()
    right = page.get_by_role("region", name="Right evidence")
    right.get_by_role("button", name="Zoom in").click()
    expect(page.get_by_text("125%", exact=True)).to_have_count(2)
    right.get_by_role("button", name="Fit page").click()
    right.get_by_role("button", name="Rotate right").click()
    right.get_by_role("button", name="Select region").click()
    box = right.locator("img").bounding_box()
    page.mouse.move(box["x"] + box["width"] * 0.37, box["y"] + box["height"] * 0.12)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] * 0.48, box["y"] + box["height"] * 0.79, steps=6)
    page.mouse.up()
    see("Clear region")
    right.get_by_role("button", name="Rotate left").click()
    btn("Swap")
    loaded("Right")
    loaded()
    btn("Swap")
    loaded()
    loaded("Right")
    home()
    shot("09_comparison")
    field("Observation title", "Reported parcel areas differ")
    field(
        "Description",
        "The annexure reads 0.82 ha. The parcel register reads 0.84 ha. Request clarification from a reviewer.",
    )
    page.get_by_label("Observation category").select_option("measurement_difference")
    page.get_by_text("Human observation", exact=True).scroll_into_view_if_needed()
    shot("10_observation")
    btn("Save observation")
    see("Human observation saved")
    saved = page.request.get(case_api + "/observations").json()[0]
    assert saved["left"]["page"] == 2 and saved["right"]["region"]
    assert abs(saved["right"]["region"]["x"] - 0.12) < 0.02
    btn("Single view")
    page.get_by_label("Left document").select_option(parcel["id"])
    page.get_by_text("Version history ·", exact=False).click()
    page.get_by_label("New version", exact=True).set_input_files(image_file("Revised.png", updated))
    field("Replacement reason", "Reissued teaching sheet")
    btn("Upload version")
    see("New version saved")
    see("Current · Revised.png")
    page.get_by_text("Version history ·", exact=False).scroll_into_view_if_needed()
    shot("11_versions")
    btn("View v1")
    loaded()
    btn("Verify integrity")
    see("Historical version")
    btn("View v2")
    loaded()
    btn("Verify integrity")
    see("Ready for OCR")
    home()
    shot("12_integrity")
    page.reload(wait_until="networkidle")
    btn("Reopen sources")
    see("Clear region")
    assert page.get_by_label("Right version").input_value() == parcel["latest_version"]["id"]
    loaded()
    loaded("Right")
    compare_path = page.url.removeprefix(web)
    library = "/documents?case_id=" + case_path.split("/")[-1]
    go(library)

    def readiness():
        return page.request.get(case_api + "/readiness").json()

    assert readiness()["doc_count"] == 4
    page.on("dialog", lambda d: d.accept("Teaching review complete") if d.type == "prompt" else d.accept())
    page.locator("article").filter(has_text="Revised.png").get_by_role("button", name="Archive").click()
    see("Document archived.")
    assert readiness()["doc_count"] == 3
    page.get_by_label("Include archived").check()
    see("Restore")
    shot("13_archive")
    btn("Restore")
    see("Document restored.")
    assert readiness()["doc_count"] == 4
    go("/research/dataset")
    btn("Tamil Nadu (5)")
    btn("Create Research Sandbox Investigation")
    see("Synthetic Research Case")
    tab("Documents")
    expect(page.locator("main article")).to_have_count(5)
    assert page.request.get(api + "/api/v1/documents").json()["total"] == 4
    for w, h in sizes:
        page.set_viewport_size({"width": w, "height": h})
        for url in ["/", case_path + "?tab=Documents", library, compare_path, "/research/integrity"]:
            go(url)
            if url == compare_path:
                btn("Reopen sources")
                see("Clear region")
                loaded()
                loaded("Right")
                home()
                shot("compare_" + str(w))
            if w == 390 and url == library:
                shot("mobile_library")
            if w == 390 and "tab=" in url:
                shot("mobile_workspace")
            check()
        print(w, h, "PASS", flush=True)
    print("Console", errors, "Failures", failures, "HTTP errors", intentional, flush=True)
    assert not errors and not failures and not intentional
    print("Phase 2B workflow PASS", flush=True)


def run(check=workflow):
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
                check(browser, settings)
        finally:
            vite.terminate()
            vite.wait()
            server.should_exit = True
            thread.join(10)


if __name__ == "__main__":
    run()
