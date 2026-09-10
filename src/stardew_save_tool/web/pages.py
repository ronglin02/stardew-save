"""Static tool pages and their content security policies."""
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

STATIC_DIR = Path(__file__).with_name("static")
router = APIRouter()


def _page(name: str, *, hidden: bool = False) -> FileResponse:
    path = STATIC_DIR / name
    if name == "predictor.html":
        # The upstream predictor renders save-derived strings with innerHTML.
        # Blocking inline script/event handlers keeps a crafted local save from
        # reaching authenticated Agent APIs on the same origin.
        csp = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'none'; frame-src 'none'; "
            "object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
        )
    elif name == "volcano.html":
        csp = (
            "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
            "connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
        )
    else:
        ancestors = "'none'" if hidden else "'self'"
        csp = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'self'; object-src 'none'; "
            f"base-uri 'none'; frame-ancestors {ancestors}"
        )
    response = FileResponse(
        path,
        media_type="text/html",
        headers={"Cache-Control": "no-cache", "Content-Security-Policy": csp},
    )
    if hidden:
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
        response.headers["Referrer-Policy"] = "no-referrer"
    return response


@router.get("/", include_in_schema=False)
async def home() -> FileResponse:
    return _page("index.html")


@router.get("/predictor", include_in_schema=False)
@router.get("/predictor/", include_in_schema=False)
async def predictor() -> FileResponse:
    return _page("predictor.html")


@router.get("/_valley-agent", include_in_schema=False)
@router.get("/_valley-agent/", include_in_schema=False)
async def hidden_agent() -> FileResponse:
    return _page("agent.html", hidden=True)


@router.get("/_valley-agent/admin", include_in_schema=False)
async def hidden_admin() -> FileResponse:
    return _page("admin.html", hidden=True)


@router.get("/volcano", include_in_schema=False)
@router.get("/volcano/", include_in_schema=False)
async def volcano() -> FileResponse:
    return _page("volcano.html")


@router.get("/crops", include_in_schema=False)
@router.get("/crops/", include_in_schema=False)
async def crops() -> FileResponse:
    return _page("crops.html")
