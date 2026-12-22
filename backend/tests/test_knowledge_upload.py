"""知识库上传管线回归测试（不依赖 MySQL/Redis/Neo4j）。"""

import asyncio
import io
import json
import shutil
import sys
import uuid
import zipfile
from pathlib import Path

import pytest
import pymupdf
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.datastructures import Headers, UploadFile

TEST_BACKEND_ROOT = Path(__file__).resolve().parents[1]
TEST_DATA_ROOT = Path(__file__).parent / "__upload_test_data"
for import_path in (str(TEST_BACKEND_ROOT), str(TEST_BACKEND_ROOT / "app")):
    if import_path not in sys.path:
        sys.path.insert(0, import_path)

from app.rag.vector_store import VectorStoreService
from app.services import knowledge_service as knowledge_service_module
from app.services.knowledge_service import KnowledgeService
from app.utils import image_extractor


def make_upload(filename: str, content: bytes, mime: str) -> UploadFile:
    return UploadFile(
        filename=filename,
        file=io.BytesIO(content),
        size=len(content),
        headers=Headers({"content-type": mime}),
    )


def make_docx(text: str) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr(
            "word/document.xml",
            (
                '<w:document xmlns:w="http://schemas.openxmlformats.org/'
                'wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>'
                f"{text}</w:t></w:r></w:p></w:body></w:document>"
            ),
        )
    return buffer.getvalue()


def make_pptx(text: str) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("ppt/presentation.xml", "<p:presentation/>")
        archive.writestr(
            "ppt/slides/slide1.xml",
            (
                '<p:sld xmlns:p="http://schemas.openxmlformats.org/'
                'presentationml/2006/main" xmlns:a="http://schemas.openxmlformats.org/'
                'drawingml/2006/main"><p:cSld><p:spTree><p:sp><p:txBody><a:p>'
                f"<a:r><a:t>{text}</a:t></a:r>"
                "</a:p></p:txBody></p:sp></p:spTree></p:cSld></p:sld>"
            ),
        )
    return buffer.getvalue()


def parse_event(event: str) -> dict:
    payload = next(
        line[6:] for line in event.splitlines() if line.startswith("data: ")
    )
    return json.loads(payload)


async def collect_events(files: list[UploadFile], user_id: str = "test-user") -> list[dict]:
    service = KnowledgeService()
    return [
        parse_event(event)
        async for event in service.handle_add_vector_multiple_stream(files, user_id)
    ]


@pytest.fixture()
def upload_environment(monkeypatch):
    import app.graph.services.graph_service as graph_service

    async def no_graph_extraction(*args, **kwargs):
        return True

    TEST_DATA_ROOT.mkdir(parents=True, exist_ok=True)
    temp_dir = TEST_DATA_ROOT / uuid.uuid4().hex
    temp_dir.mkdir()
    monkeypatch.setattr(graph_service, "maybe_schedule_doc_extraction", no_graph_extraction)
    monkeypatch.setattr(VectorStoreService().md5_store, "base_dir", str(temp_dir))
    try:
        yield temp_dir
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def test_stream_upload_processes_txt_md_docx_and_pptx(upload_environment):
    files = [
        make_upload("notes.txt", ("上传回归测试。" * 100).encode("utf-8"), "text/plain"),
        make_upload(
            "notes.md",
            ("# Markdown 上传测试\n\n公式权重：`w = a * b`。\n" * 30).encode("utf-8"),
            "text/markdown",
        ),
        make_upload(
            "report.docx",
            make_docx("DOCX 上传测试内容。"),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ),
        make_upload(
            "slides.pptx",
            make_pptx("PPTX 上传测试内容。"),
            "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        ),
    ]

    events = asyncio.run(collect_events(files))

    event_types = [event["event_type"] for event in events]
    assert event_types[0] == "start"
    assert event_types[-1] == "finish"
    assert "error" not in event_types
    assert event_types.count("completed") == 4
    assert events[-1]["success_count"] == 4
    assert events[-1]["failed_count"] == 0
    assert all(
        event.get("chunk_count", 0) > 0
        for event in events
        if event["event_type"] == "slicing_completed"
    )
    assert all(event.get("progress", 0) < 100 for event in events[:-1])

    records = asyncio.run(
        VectorStoreService().md5_store.get_all_md5_records("test-user")
    )
    assert len(records) == 4


def test_upload_rejects_disguised_binary_and_oversized_file(upload_environment, monkeypatch):
    monkeypatch.setattr(knowledge_service_module, "MAX_FILE_SIZE", 100)
    service = KnowledgeService()
    files = [
        make_upload("fake.pdf", b"MZ" + b"\x00" * 20, "application/pdf"),
        make_upload("large.txt", b"x" * 200, "text/plain"),
    ]

    valid_files, error_events, total_files = asyncio.run(
        service._validate_and_read_files(files)
    )

    assert total_files == 2
    assert valid_files == []
    assert len(error_events) == 2
    messages = {
        parse_event(event)["filename"]: parse_event(event)["error_message"]
        for event in error_events
    }
    assert "类型" in messages["fake.pdf"]
    assert "大小不能超过" in messages["large.txt"]


def test_pdf_vector_graphics_are_rendered_as_page_previews(tmp_path, monkeypatch):
    pdf_path = tmp_path / "vector-chart.pdf"
    doc = pymupdf.open()
    page = doc.new_page(width=420, height=280)
    page.draw_rect(pymupdf.Rect(50, 50, 370, 220), color=(0.2, 0.4, 0.8), fill=(0.9, 0.95, 1))
    page.draw_line((80, 180), (200, 80), color=(0.8, 0.2, 0.2), width=3)
    doc.save(pdf_path)
    doc.close()

    output_dir = tmp_path / "images"
    output_dir.mkdir()
    monkeypatch.setattr(
        image_extractor,
        "get_image_storage_dir",
        lambda _user_id, _md5: str(output_dir),
    )

    result = image_extractor.extract_images_from_pdf(
        str(pdf_path), "test-user", "vector-md5"
    )

    assert result[0] == ["p0_page.png"]
    assert (output_dir / "p0_page.png").stat().st_size > 0


def test_md5_store_preserves_records_and_deletes_last_one(upload_environment):
    store = VectorStoreService().md5_store

    async def scenario():
        await store.save_md5_hex("md5-one", "one.txt", "one.txt", "test-user")
        await store.save_md5_hex("md5-two", "two.txt", "two.txt", "test-user")
        assert len(await store.get_all_md5_records("test-user")) == 2

        assert await store.delete_by_filename("test-user", "one.txt") == "md5-one"
        assert len(await store.get_all_md5_records("test-user")) == 1

        assert await store.delete_by_filename("test-user", "two.txt") == "md5-two"
        assert await store.get_all_md5_records("test-user") == []

    asyncio.run(scenario())


def test_duplicate_upload_is_skipped(upload_environment):
    content = ("重复上传测试。" * 30).encode("utf-8")
    first_events = asyncio.run(
        collect_events([make_upload("duplicate.txt", content, "text/plain")])
    )
    second_events = asyncio.run(
        collect_events([make_upload("duplicate.txt", content, "text/plain")])
    )

    assert first_events[-1]["success_count"] == 1
    duplicate = next(
        event for event in second_events if event["event_type"] == "completed"
    )
    assert "跳过重复入库" in duplicate["message"]
    records = asyncio.run(
        VectorStoreService().md5_store.get_all_md5_records("test-user")
    )
    assert len(records) == 1


def test_single_upload_route_is_registered_and_uses_pipeline(upload_environment):
    import app.router.knowledge as knowledge_router_module

    app = FastAPI()
    app.include_router(knowledge_router_module.knowledge_router)
    app.dependency_overrides[knowledge_router_module.get_current_user_id] = lambda: "test-user"
    client = TestClient(app)

    response = client.post(
        "/knowledge/add/single",
        files={"file": ("route.txt", b"route upload test", "text/plain")},
    )

    assert response.status_code == 200
    assert "上传成功" in response.json()["message"]


def test_stream_upload_route_emits_finish(upload_environment):
    import app.router.knowledge as knowledge_router_module

    app = FastAPI()
    app.include_router(knowledge_router_module.knowledge_router)
    app.dependency_overrides[knowledge_router_module.get_current_user_id] = lambda: "test-user"
    client = TestClient(app)

    response = client.post(
        "/knowledge/add/multiple/stream",
        files={"files": ("stream.txt", b"stream route test", "text/plain")},
    )

    assert response.status_code == 200
    events = [parse_event(event) for event in response.text.split("\n\n") if event.strip()]
    assert events[0]["event_type"] == "start"
    assert events[-1]["event_type"] == "finish"
    assert events[-1]["success_count"] == 1
