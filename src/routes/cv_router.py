import logging

from fastapi import APIRouter, File, Request, UploadFile, status
from fastapi.responses import JSONResponse

from controllers import CvController
from controllers.cv_controller import CvOperationError
from helpers.cv_storage import InvalidFileReference, safe_project_id
from models.enums import ResponseSignal

logger = logging.getLogger(__name__)


cv_router = APIRouter(
    prefix="/api/v1/cv",
    tags=["cv"],
)


def _error_response(exc: CvOperationError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content=exc.content)


@cv_router.post("/upload/{project_id}", response_class=JSONResponse)
async def upload_file(
    project_id: str,
    file: UploadFile = File(...),
):
    try:
        project_id = safe_project_id(project_id)
    except InvalidFileReference as exc:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"message": str(exc)},
        )

    try:
        file_id, message = await CvController().store_upload(file, project_id)
    except CvOperationError as exc:
        return _error_response(exc)

    return JSONResponse(
        status_code=status.HTTP_201_CREATED,
        content={
            "message": message,
            "file_id": file_id,
        },
    )


@cv_router.post("/process/{project_id}", response_class=JSONResponse)
async def process_cv(
    request: Request,
    project_id: str,
    file_id: str,
):
    try:
        project_id = safe_project_id(project_id)
    except InvalidFileReference as exc:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"message": str(exc)},
        )

    # generation client is created at application startup
    generation_client = getattr(request.app, "generation_client", None)

    try:
        parsed_data = await CvController().process_upload(
            project_id,
            file_id,
            generation_client,
        )
    except CvOperationError as exc:
        return _error_response(exc)

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "signal": ResponseSignal.FILE_PARSED_SUCCESSFULLY.value,
            "file_id": file_id,
            "data": parsed_data,
        },
    )
