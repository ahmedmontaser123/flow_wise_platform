"""Small, dependency-free helpers for staged CV files.

Kept free of controller imports so routers, controllers and repositories can
share the same path-safety and hashing rules without circular imports.
"""
import hashlib
import os
import re


class InvalidFileReference(ValueError):
    """Raised when a file reference is not a single safe path segment."""


def safe_file_id(file_id: str | None) -> str:
    candidate = (file_id or "").strip()
    if not candidate or os.path.basename(candidate) != candidate:
        raise InvalidFileReference("Invalid CV file reference.")
    return candidate


def safe_project_id(project_id: str | None) -> str:
    project = project_id or ""
    if not re.fullmatch(r"[A-Za-z0-9_-]+", project):
        raise InvalidFileReference("invalid project id")
    return project


def hash_file(file_path: str, chunk_size: int) -> str:
    file_hash = hashlib.sha256()
    with open(file_path, "rb") as stored_file:
        while chunk := stored_file.read(chunk_size):
            file_hash.update(chunk)
    return file_hash.hexdigest()
