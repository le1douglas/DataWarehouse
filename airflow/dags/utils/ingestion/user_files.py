# the user files folder: every file a person or a program hands on (USER_FILES_DIR in the env file)
# - imported as utils.ingestion.user_files: the dags folder is on the python path
# - mounted at USER_FILES_MOUNT (docker/compose.yaml): the env file picks dev's or prod's folder, not the code
# - a file_path is relative to the folder
import os
from pathlib import Path

from utils.ingestion.refused_at_ingest import RefusedAtIngest


def _get_root() -> Path:
    return Path(os.environ["USER_FILES_MOUNT"]).resolve()


def _get_path(file_path: str) -> Path:
    return (_get_root() / file_path).resolve()


def get_uri(file_path: str) -> str:
    # the uri of the path asked for, even when no file is there
    return _get_path(file_path).as_uri()


def read(file_path: str) -> bytes:
    # the file's content
    # - the file must be inside the folder, and be there
    # - a typo is refused like any other file ingest cannot take
    root = _get_root()
    path = _get_path(file_path)
    if not path.is_relative_to(root):
        raise RefusedAtIngest(f"{file_path} is outside the user files folder {root}")
    if not path.is_file():
        raise RefusedAtIngest(f"{path} is missing or not a file")
    return path.read_bytes()
