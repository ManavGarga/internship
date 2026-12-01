from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import settings
from app.routers import rfqs
from app.schemas.error import ErrorDetail, ErrorResponse
from app.utils.exceptions import AppException

app = FastAPI(title=settings.APP_NAME)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AppException)
async def app_exception_handler(_: Request, exc: AppException) -> JSONResponse:
    payload = ErrorResponse(
        error=exc.error,
        message=exc.message,
        details=[ErrorDetail(**detail) for detail in exc.details],
    )
    return JSONResponse(status_code=exc.status_code, content=payload.model_dump())


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    _: Request, exc: RequestValidationError
) -> JSONResponse:
    details: list[ErrorDetail] = []
    for err in exc.errors():
        loc_parts = [str(part) for part in err.get("loc", []) if part != "body"]
        field_name = ".".join(loc_parts) if loc_parts else None
        msg = err.get("msg", "Invalid value")
        if msg.startswith("Value error, "):
            msg = msg.removeprefix("Value error, ")
        details.append(ErrorDetail(field=field_name, message=msg))

    payload = ErrorResponse(
        error="VALIDATION_ERROR",
        message="Request validation failed.",
        details=details,
    )
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=payload.model_dump(),
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(
    _: Request, exc: StarletteHTTPException
) -> JSONResponse:
    payload = ErrorResponse(
        error="HTTP_ERROR",
        message=str(exc.detail),
        details=[],
    )
    return JSONResponse(status_code=exc.status_code, content=payload.model_dump())


@app.exception_handler(IntegrityError)
async def integrity_exception_handler(_: Request, __: IntegrityError) -> JSONResponse:
    payload = ErrorResponse(
        error="CONFLICT",
        message="Database constraint violated.",
        details=[],
    )
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content=payload.model_dump(),
    )


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(rfqs.router, prefix=settings.API_V1_PREFIX)
