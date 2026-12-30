"""Use the running production stack like a recruiter and a candidate would.

The other tests run inside Python. This one covers what they cannot: the image, Caddy, the
worker, the mail server and the protocol of the model service. See test.env for how to start
the stack. It needs nothing but Python.
"""

import contextlib
import http.client
import io
import json
import os
import re
import ssl
import time
import urllib.request
import zipfile
from uuid import uuid4

MAILPIT = f"http://127.0.0.1:{os.environ.get('MAIL_PORT', '8025')}/api/v1"
TLS = ssl._create_unverified_context()  # Caddy signs certificates for localhost itself
API = "/api/v1"
ANSWER = (
    "We moved our billing jobs to PostgreSQL and found that two workers charged a customer twice. "
    "I added a unique key for every payment, and wrote a test that runs both workers at once. "
    "Since then we have processed two million payments without a single duplicate in the ledger."
)


def call(method, path, body=None, token=None):
    connection = http.client.HTTPSConnection("localhost", context=TLS, timeout=15)
    headers = {}
    if isinstance(body, bytes):
        headers["Content-Type"] = "multipart/form-data; boundary=border"
    elif body is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(body)
    if token:
        headers["Authorization"] = f"Bearer {token}"
    connection.connect()
    # Caddy answers and hangs up before a file that is too large has arrived completely.
    with contextlib.suppress(BrokenPipeError, ConnectionResetError):
        connection.request(method, path, body, headers)
    response = connection.getresponse()
    content = response.read()
    is_json = "json" in response.headers.get("Content-Type", "")
    return response.status, json.loads(content) if is_json and content else content


def expect(status, method, path, body=None, token=None):
    actual, data = call(method, path, body, token)
    assert actual == status, f"{method} {path}: expected {status}, got {actual}: {data}"
    print(f"ok  {status} {method} {path}")
    return data


def wait_for(description, attempt, seconds=60):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            if result := attempt():
                return result
        except OSError:
            pass  # not listening yet
        time.sleep(0.5)
    raise SystemExit(f"Gave up waiting for {description}")


def wait_for_status(status, path, token):
    def attempt():
        data = call("GET", path, token=token)[1]
        assert data["status"] != "failed", data
        return data if data["status"] == status else None

    data = wait_for(f"{path} to be {status}", attempt)
    print(f"ok  {path} is {status}")
    return data


def emailed_code(address):
    def find():
        with urllib.request.urlopen(f"{MAILPIT}/search?query=to:{address}") as response:
            messages = json.load(response)["messages"]
        return messages and re.search(r"\d{6}", messages[0]["Subject"]).group()

    return wait_for("the email", find)


def sign_in(name):
    email = f"{uuid4().hex}@example.com"
    expect(202, "POST", f"{API}/auth/code", {"email": email})
    code = emailed_code(email)
    wrong = "000000" if code != "000000" else "111111"
    expect(400, "POST", f"{API}/auth/session", {"email": email, "code": wrong})
    token = expect(201, "POST", f"{API}/auth/session", {"email": email, "code": code})["token"]
    expect(400, "POST", f"{API}/auth/session", {"email": email, "code": code})  # works only once
    expect(200, "PATCH", f"{API}/me", {"full_name": name}, token)
    return token


def word_file(text):
    """The smallest file that counts as a Word document."""
    base = "http://schemas.openxmlformats.org"
    word = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
    relations = "application/vnd.openxmlformats-package.relationships+xml"
    office = f"{base}/officeDocument/2006/relationships/officeDocument"
    main = f"{base}/wordprocessingml/2006/main"
    file = io.BytesIO()
    with zipfile.ZipFile(file, "w") as archive:
        archive.writestr(
            "[Content_Types].xml",
            f'<Types xmlns="{base}/package/2006/content-types">'
            f'<Default Extension="rels" ContentType="{relations}"/>'
            f'<Override PartName="/word/document.xml" ContentType="{word}"/></Types>',
        )
        archive.writestr(
            "_rels/.rels",
            f'<Relationships xmlns="{base}/package/2006/relationships">'
            f'<Relationship Id="r1" Type="{office}" Target="word/document.xml"/></Relationships>',
        )
        archive.writestr(
            "word/document.xml",
            f'<w:document xmlns:w="{main}"><w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p>'
            "</w:body></w:document>",
        )
    return file.getvalue()


def upload(content):
    return (
        b'--border\r\nContent-Disposition: form-data; name="file"; filename="cv.docx"\r\n\r\n'
        + content
        + b"\r\n--border--\r\n"
    )


def main():
    wait_for("the app", lambda: call("GET", f"{API}/jobs")[0] == 200)

    for path in ("/metrics", "/health/ready", "/docs", "/openapi.json"):
        expect(404, "GET", path)
    assert b"AI Interview" in expect(200, "GET", "/")
    expect(200, "GET", "/app.js")

    recruiter = sign_in("Meera")
    expect(201, "POST", f"{API}/company", {"name": "Northwind"}, recruiter)
    job = {"title": "Engineer", "description": "Payments", "skills": ["SQL"], "question_count": 2}
    job_path = f"{API}/jobs/{expect(201, 'POST', f'{API}/jobs', job, recruiter)['id']}"

    candidate = sign_in("Asha")
    text = "Engineer who has worked with Python, SQL and Docker for six years. " * 2
    cv = upload(word_file(text))
    cv_id = expect(202, "POST", f"{API}/cvs", cv, candidate)["id"]
    cv = wait_for_status("ready", f"{API}/cvs/{cv_id}", candidate)
    assert cv["profile"]["skills"] == ["Python", "Docker", "SQL"], cv
    expect(415, "POST", f"{API}/cvs", upload(b"not a document"), candidate)
    assert call("POST", f"{API}/cvs", upload(bytes(7_000_000)), candidate)[0] == 413
    print("ok  413 for a file that is too large")

    path = expect(202, "POST", f"{job_path}/interviews", {"cv_id": cv_id}, candidate)["id"]
    path = f"{API}/interviews/{path}"
    wait_for_status("ready", path, candidate)
    interview = expect(200, "POST", f"{path}/start", token=candidate)
    for text in (ANSWER, "I do not know."):
        answer = {"question_id": interview["question"]["id"], "text": text}
        interview = expect(200, "POST", f"{path}/answers", answer, candidate)

    report = wait_for_status("completed", f"{path}/report", recruiter)
    assert [q["score"] for q in report["questions"]] == [100, 17], report
    expect(403, "GET", f"{path}/report", token=candidate)
    expect(200, "POST", f"{path}/decision", {"decision": "advance"}, recruiter)

    expect(204, "DELETE", f"{API}/me", token=candidate)
    assert expect(200, "GET", f"{job_path}/candidates", token=recruiter)["total"] == 0
    print("ok  deleting the account deleted the CV and the interview")

    email = {"email": f"{uuid4().hex}@example.com"}
    statuses = [call("POST", f"{API}/auth/code", email)[0] for _ in range(10)]
    assert statuses[0] == 202, statuses
    assert statuses[-1] == 429, statuses
    print("ok  429 when asking for too many codes")


if __name__ == "__main__":
    main()
