from enum import Enum

class ResponseSignal(str,Enum):
    FILE_TYPE_NOT_ALLOWED = "file type is not allowed"
    FILE_TOO_LARGE = "file size is too larg"
    FILE_SIZE_NOT_EXIST = "file size is not exist"
    FILE_UPLOADED_SUCCESSFULLY = "file uploaded successfully"
    FILE_CONTENT_EMPTY = "file content is empty"
    FILE_CONTENT_INVALID = "file content invalid"
    FILE_CONTENT_IMAGE_ONLY = "file content has image"
    FILE_UPLOAD_FAILED = "file uploaded failed"
    FILE_PARSED_SUCCESSFULLY = "file parssed successfully"
    FILE_PARSING_FAILED = "file parssing failed"
    MODEL_NOT_AVAILABLE = "model not available"
    INVALID_FILE_ID = "invalid file id"
      