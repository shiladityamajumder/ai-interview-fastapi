import io
import zipfile

import pytest

from app.cvs import extract
from app.cvs.service import MAX_BYTES, keep_mentioned
from tests.conftest import run_tasks, upload
from tests.files import make_docx, make_pdf


async def read(client, content, name="cv.pdf"):
    cv = (await upload(client, content, name)).json()
    assert cv["status"] == "reading"
    await run_tasks()
    return (await client.get(f"/cvs/{cv['id']}")).json()


@pytest.mark.parametrize("make", [make_pdf, make_docx])
async def test_reads_pdf_and_word(candidate, make):
    cv = await read(candidate, make())
    assert cv["status"] == "ready"
    assert {"Python", "PostgreSQL", "Redis"} <= set(cv["profile"]["skills"])


async def test_scans_are_refused_with_an_explanation(candidate):
    cv = await read(candidate, make_pdf(lines=()))
    assert (cv["status"], cv["problem"]) == ("failed", extract.NO_TEXT)


@pytest.mark.parametrize("content", [b"%PDF-1.7 broken", b"PK\x03\x04 broken"])
async def test_broken_files_fail_cleanly(candidate, content):
    cv = await read(candidate, content)
    assert (cv["status"], cv["problem"]) == ("failed", extract.UNREADABLE)


async def test_zip_bombs_are_not_unpacked(candidate):
    file = io.BytesIO()
    with zipfile.ZipFile(file, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", b"0" * (extract.MAX_UNPACKED + 1))
    cv = await read(candidate, file.getvalue())
    assert cv["problem"] == extract.UNREADABLE


async def test_a_file_that_never_finishes_is_stopped(monkeypatch):
    monkeypatch.setattr(extract, "SECONDS", 0.01)
    with pytest.raises(extract.PermanentError):
        await extract.extract_text(make_pdf())


async def test_other_files_are_refused(candidate):
    assert (await upload(candidate, b"MZ program", "cv.pdf")).status_code == 415
    too_large = await upload(candidate, b"%PDF-" + b"0" * MAX_BYTES)
    assert too_large.status_code == 413


async def test_the_file_name_is_harmless(candidate):
    response = await upload(candidate, name="../../etc/pass\x07wd.pdf")
    assert "/" not in response.json()["filename"]
    assert response.json()["filename"].isprintable()


async def test_cvs_are_private(candidate, sign_in):
    cv = (await upload(candidate)).json()
    stranger = await sign_in("stranger@example.com")
    assert (await stranger.get(f"/cvs/{cv['id']}")).status_code == 404
    assert (await stranger.delete(f"/cvs/{cv['id']}")).status_code == 404
    assert (await stranger.get("/cvs")).json() == {"items": [], "total": 0}


async def test_a_cv_deleted_before_it_was_read(candidate):
    cv = (await upload(candidate)).json()
    assert (await candidate.delete(f"/cvs/{cv['id']}")).status_code == 204
    await run_tasks()
    assert (await candidate.get("/cvs")).json()["total"] == 0


async def test_recruiters_have_no_cv(recruiter):
    assert (await upload(recruiter)).json()["code"] == "candidates_only"


def test_invented_skills_are_dropped():
    text = "I write C++ and\nmachine  learning code, mostly in Python."
    skills = ["C++", "Machine Learning", "python", "Python", "Java", "C", ""]
    assert keep_mentioned(skills, text) == ["C++", "Machine Learning", "Python"]
