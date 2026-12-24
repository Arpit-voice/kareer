import io
import zipfile

import pytest
from docx import Document
from fastapi import HTTPException

from app.api import extract_resume_text


def test_extracts_docx_and_text():
    doc = Document()
    doc.add_paragraph('Software engineer with Python, React and FastAPI experience building useful applications.')
    data = io.BytesIO()
    doc.save(data)
    assert 'FastAPI' in extract_resume_text(data.getvalue(), 'resume.docx')
    assert 'React' in extract_resume_text(b'React developer with experience building user interfaces and web applications.', 'resume.txt')


@pytest.mark.parametrize('data,name', [
    (b'not a pdf', 'resume.pdf'),
    (b'hello', 'resume.txt'),
    (b'x' * (2 * 1024 * 1024 + 1), 'resume.txt'),
])
def test_rejects_invalid_or_oversized_files(data, name):
    with pytest.raises(HTTPException):
        extract_resume_text(data, name)


def test_rejects_oversized_expanded_docx():
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('large.xml', 'x' * (16 * 1024 * 1024))
    with pytest.raises(HTTPException):
        extract_resume_text(output.getvalue(), 'resume.docx')
