"""Get the text out of a PDF or Word file.

Files come from strangers, and a hostile one can make a parser use all memory or never
finish. So this runs as a program of its own, which can be stopped: `extract_text` starts
it, sends the file to its standard input, and reads the text from its output.
"""

import asyncio
import io
import sys
import zipfile

from app.queue import PermanentError

MAX_PAGES = 20
MAX_CHARACTERS = 40_000
MAX_UNPACKED = 50 * 1024 * 1024
MAX_MEMORY = 1024 * 1024 * 1024
SECONDS = 30

UNREADABLE = "This file could not be read. Save it as PDF again and upload that."
NO_TEXT = "This file contains hardly any text. A scan or photo does not work."


def looks_supported(content: bytes) -> bool:
    """Check what the file is, not what its name says."""
    return content.startswith((b"%PDF-", b"PK\x03\x04"))


async def extract_text(content: bytes) -> str:
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "app.cvs.extract",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        async with asyncio.timeout(SECONDS):
            output, _ = await process.communicate(content)
    except TimeoutError:
        raise PermanentError(UNREADABLE) from None
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()
    if process.returncode != 0:
        raise PermanentError(UNREADABLE)
    text = output.decode()
    if len(text.split()) < 20:
        raise PermanentError(NO_TEXT)
    return text


def _read_pdf(content: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(content))
    return "\n".join(page.extract_text() for page in reader.pages[:MAX_PAGES])


def _read_docx(content: bytes) -> str:
    from docx import Document
    from docx.table import Table

    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        if sum(entry.file_size for entry in archive.infolist()) > MAX_UNPACKED:
            raise ValueError("unpacks to too much data")
    lines: list[str] = []
    for block in Document(io.BytesIO(content)).iter_inner_content():
        if isinstance(block, Table):  # many CVs are laid out as tables
            lines += (" | ".join(cell.text for cell in row.cells) for row in block.rows)
        else:
            lines.append(block.text)
    return "\n".join(lines)


def main() -> None:
    if sys.platform != "win32":
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (MAX_MEMORY, MAX_MEMORY))
        resource.setrlimit(resource.RLIMIT_CPU, (SECONDS, SECONDS))
    content = sys.stdin.buffer.read()
    text = _read_pdf(content) if content.startswith(b"%PDF-") else _read_docx(content)
    text = text.replace("\x00", "")[:MAX_CHARACTERS]
    sys.stdout.buffer.write(text.encode(errors="ignore"))


if __name__ == "__main__":
    main()
