from .Base_controller import BaseController
from .process_controller import ProcessController
from .project_controller import ProjectController
from helpers.cv_storage import InvalidFileReference, safe_file_id
from models.enums import FileContent, ResponseSignal
from fastapi import UploadFile, status
from langchain_community.document_loaders.parsers import PyMuPDFParser
from langchain_core.documents.base import Blob
from starlette.concurrency import run_in_threadpool
import aiofiles
import logging
import pymupdf
import re
import os


logger = logging.getLogger(__name__)


class CvOperationError(Exception):
    """Carries the HTTP status and JSON body for a failed CV operation."""

    def __init__(self, status_code: int, content: dict):
        self.status_code = status_code
        self.content = content
        super().__init__(
            content.get("message") or content.get("signal") or "cv error"
        )


class CvController(BaseController):

    def __init__(self):
        super().__init__()
        self.scale_size = 1024 * 1024

    def validate_file_metadata(self, file: UploadFile):

        # Validate file type
        if file.content_type != FileContent.FILE_EXTENSION_PDF.value:
            return False, ResponseSignal.FILE_TYPE_NOT_ALLOWED.value

        # Validate file size
        if file.size is None:
            return False, ResponseSignal.FILE_SIZE_NOT_EXIST.value

        if file.size == 0:
            return False, ResponseSignal.FILE_CONTENT_EMPTY.value

        if file.size > FileContent.FILE_SIZE.value * self.scale_size:
            return False, ResponseSignal.FILE_TOO_LARGE.value

        return True, ResponseSignal.FILE_UPLOADED_SUCCESSFULLY.value

    async def validate_file_content(self, file: UploadFile):

        content = await file.read()
        await file.seek(0)

        try:
            # Check if PDF contains images
            with pymupdf.open(stream=content, filetype="pdf") as pdf:
                has_images = any(
                    page.get_image_info()
                    for page in pdf
                )

                extracted_text = "\n".join(
                       page.get_text() for page in pdf
                    ).strip()

            if has_images:
               return False, ResponseSignal.FILE_CONTENT_IMAGE_ONLY.value


            if not extracted_text:
               return False, ResponseSignal.FILE_CONTENT_EMPTY.value

            
        except Exception:
            return False, ResponseSignal.FILE_CONTENT_INVALID.value

        

        return True, ResponseSignal.FILE_UPLOADED_SUCCESSFULLY.value

    async def validate_cv(self, file: UploadFile):

            is_valid, message = self.validate_file_metadata(file)

            if not is_valid:
                return False, message

            is_valid, message = await self.validate_file_content(file)

            if not is_valid:
                return False, message

            return True, ResponseSignal.FILE_UPLOADED_SUCCESSFULLY.value
    
    async def generate_unique_path(self,original_name,project_id):
        # generate random key 
        random_key = self.generate_random_key()
        # get file in project
        project_path = ProjectController().get_project_path(project_id=project_id)

        # clean file name 
        cleaned_file_name = self.clean_file_name(original_name)

        # make join if path exist
        new_file_path = os.path.join(
            project_path,
            random_key + "_" + cleaned_file_name
        )


        #if same cv passed again 
        while os.path.exists(new_file_path):
            random_key = self.generate_random_key()
            new_file_path = os.path.join(
                project_path,
                random_key + "_" + cleaned_file_name
            )

        return new_file_path , random_key + "_" + cleaned_file_name

    def clean_file_name(self, file_name):
       # remove any special characters except . and underscore from the file name using regex
       return re.sub(r'[^\w.]', '_', file_name)

    async def store_upload(self, file: UploadFile, project_id: str) -> tuple[str, str]:
        """Validate and store an uploaded CV, returning ``(file_id, message)``."""

        is_valid, message = await self.validate_cv(file)
        if not is_valid:
            raise CvOperationError(
                status.HTTP_400_BAD_REQUEST,
                {"message": message},
            )

        ProjectController().get_project_path_and_create(project_id=project_id)
        file_path, file_id = await self.generate_unique_path(
            project_id=project_id,
            original_name=file.filename,
        )

        try:
            async with aiofiles.open(file_path, "wb") as stored_file:
                while chunk := await file.read(self.app_settings.CHUNK_SIZE):
                    await stored_file.write(chunk)
        except Exception as exc:
            raise CvOperationError(
                status.HTTP_500_INTERNAL_SERVER_ERROR,
                {"signal": ResponseSignal.FILE_UPLOAD_FAILED.value},
            ) from exc

        return file_id, message

    async def process_upload(
        self,
        project_id: str,
        file_id: str,
        generation_client,
    ) -> dict:
        """Extract and parse a staged CV, returning the parsed JSON data."""

        try:
            file_id = safe_file_id(file_id)
        except InvalidFileReference as exc:
            raise CvOperationError(
                status.HTTP_400_BAD_REQUEST,
                {"signal": ResponseSignal.INVALID_FILE_ID.value},
            ) from exc

        process_controller = ProcessController(project_id=project_id)

        file_content = await run_in_threadpool(
            process_controller.get_text_cv,
            file_id,
        )
        if not file_content:
            raise CvOperationError(
                status.HTTP_404_NOT_FOUND,
                {"signal": ResponseSignal.FILE_CONTENT_INVALID.value},
            )

        # The generation client is created at application startup.
        if generation_client is None:
            raise CvOperationError(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                {"signal": ResponseSignal.MODEL_NOT_AVAILABLE.value},
            )

        try:
            parsed_data = await run_in_threadpool(
                process_controller.extract_cv_data,
                file_content,
                generation_client,
            )
        except ValueError as exc:
            logger.warning("cv parsing returned invalid json: %s", exc)
            raise CvOperationError(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                {
                    "signal": ResponseSignal.FILE_PARSING_FAILED.value,
                    "detail": str(exc),
                },
            ) from exc

        if parsed_data is None:
            raise CvOperationError(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                {"signal": ResponseSignal.MODEL_NOT_AVAILABLE.value},
            )

        return parsed_data

