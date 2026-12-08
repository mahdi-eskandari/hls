from fastapi import APIRouter, HTTPException

from app.core.ssrf_guard import UnsafeURLError, validate_url
from app.schemas.extract import ExtractRequest, ExtractResponse
from app.services.downloader import ExtractError, extract_info, to_response

router = APIRouter()


# def معمولی (نه async) تا FastAPI آن را در threadpool اجرا کند و سرور بلاک نشود.
@router.post("/extract", response_model=ExtractResponse)
def extract(req: ExtractRequest):
    try:
        url = validate_url(req.url)
    except UnsafeURLError as e:
        raise HTTPException(status_code=400, detail={"code": "unsafe_url", "message": str(e)})

    try:
        info = extract_info(url, req.headers)
    except ExtractError as e:
        raise HTTPException(status_code=422, detail={"code": e.code, "message": e.message})

    return to_response(info)
