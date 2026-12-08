from pydantic import BaseModel, Field


class ExtractRequest(BaseModel):
    url: str
    headers: dict[str, str] | None = Field(
        default=None, description="هدرهای اختیاری: Referer, User-Agent, Cookie, Origin"
    )


class FormatInfo(BaseModel):
    format_id: str
    ext: str | None = None
    resolution: str | None = None
    height: int | None = None
    fps: float | None = None
    vcodec: str | None = None
    acodec: str | None = None
    filesize: int | None = None
    tbr: float | None = None
    kind: str  # video | audio | video+audio


class ExtractResponse(BaseModel):
    title: str
    webpage_url: str
    thumbnail: str | None = None
    duration: float | None = None
    uploader: str | None = None
    platform: str | None = None
    is_live: bool = False
    formats: list[FormatInfo]
