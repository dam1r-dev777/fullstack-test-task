import mimetypes
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status

from src.core.config import STORAGE_DIR
from src.core.database import async_session_maker
from src.models import Alert, StoredFile
from src.repositories.alert_repository import AlertRepository
from src.repositories.file_repository import FileRepository

# Size of each block streamed from the upload to disk. Only one chunk is ever
# held in memory, so RAM usage stays flat regardless of the file's size.
CHUNK_SIZE = 1024 * 1024  # 1 MB


async def list_files() -> list[StoredFile]:
    async with async_session_maker() as session:
        return await FileRepository(session).list_all()


async def list_alerts() -> list[Alert]:
    async with async_session_maker() as session:
        return await AlertRepository(session).list_all()


async def get_file(file_id: str) -> StoredFile:
    async with async_session_maker() as session:
        file_item = await FileRepository(session).get_by_id(file_id)
        if not file_item:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
        return file_item


async def create_file(title: str, upload_file: UploadFile) -> StoredFile:
    file_id = str(uuid4())
    suffix = Path(upload_file.filename or "").suffix
    stored_name = f"{file_id}{suffix}"
    stored_path = STORAGE_DIR / stored_name

    # Stream the upload to disk chunk by chunk instead of loading it whole into
    # RAM. ``upload_file.read(size)`` reads at most one chunk (offloaded to a
    # threadpool), so peak memory stays at CHUNK_SIZE even for huge files.
    size = 0
    with stored_path.open("wb") as buffer:
        while chunk := await upload_file.read(CHUNK_SIZE):
            buffer.write(chunk)
            size += len(chunk)

    if size == 0:
        stored_path.unlink(missing_ok=True)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File is empty")

    file_item = StoredFile(
        id=file_id,
        title=title,
        original_name=upload_file.filename or stored_name,
        stored_name=stored_name,
        mime_type=upload_file.content_type or mimetypes.guess_type(stored_name)[0] or "application/octet-stream",
        size=size,
        processing_status="uploaded",
    )
    async with async_session_maker() as session:
        return await FileRepository(session).create(file_item)


async def update_file(file_id: str, title: str) -> StoredFile:
    async with async_session_maker() as session:
        repository = FileRepository(session)
        file_item = await repository.get_by_id(file_id)
        if not file_item:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
        file_item.title = title
        return await repository.update(file_item)


async def delete_file(file_id: str) -> None:
    async with async_session_maker() as session:
        repository = FileRepository(session)
        file_item = await repository.get_by_id(file_id)
        if not file_item:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
        stored_path = STORAGE_DIR / file_item.stored_name
        if stored_path.exists():
            stored_path.unlink()
        await repository.delete(file_item)


async def get_file_path(file_id: str) -> tuple[StoredFile, Path]:
    file_item = await get_file(file_id)
    stored_path = STORAGE_DIR / file_item.stored_name
    if not stored_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored file not found")
    return file_item, stored_path


async def create_alert(file_id: str, level: str, message: str) -> Alert:
    alert = Alert(file_id=file_id, level=level, message=message)
    async with async_session_maker() as session:
        return await AlertRepository(session).create(alert)
