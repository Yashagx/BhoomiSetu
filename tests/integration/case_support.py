"""Local request and document builders shared by case and evidence tests."""

import io
import uuid

from PIL import Image
from pypdf import PdfWriter

cases = "/api/v1/cases"
sandbox = "/api/v1/research/sandbox/cases"
title = "சாலை • भूमि निरीक्षण"


def new(client, **extra):
    response = client.post(cases, json={"title": title, **extra})
    assert response.status_code in (200, 201), response.text
    return cases + "/" + response.json()["id"]


def picture(kind="PNG", color="blue"):
    buf = io.BytesIO()
    Image.new("RGB", (30, 40), color).save(buf, kind)
    return buf.getvalue()


def pdf(pages=1, encrypted=False):
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(320, 230)
    if encrypted:
        writer.encrypt(str(uuid.uuid4()))
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def send(client, path, data=None, name="a.png", mime="image/png"):
    return client.post(path, files={"file": (name, picture() if data is None else data, mime)})
