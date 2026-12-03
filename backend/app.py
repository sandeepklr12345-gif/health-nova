from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import accounts
from .accounts import Credentials, Signup
from .services.care_flow import recommend
from .services.nearby_care import NearbyRequest, NearbyResponse, NearbyUnavailable, add_road_estimates, find_nearby
from .services.road_eta import road_eta_enabled
from .services.symptom_intake import IntakeResponse, SymptomIntake


FRONTEND = Path(__file__).resolve().parents[1] / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    accounts.initialize()
    yield


app = FastAPI(title="Health Nova", lifespan=lifespan)
app.mount("/assets", StaticFiles(directory=FRONTEND), name="assets")


@app.exception_handler(RequestValidationError)
def invalid_request(request: Request, exc: RequestValidationError):
    errors = [
        {"loc": error["loc"], "msg": error["msg"], "type": error["type"]}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errors})


def require_same_origin(request: Request):
    origin = request.headers.get("origin")
    if origin and origin != str(request.base_url).rstrip("/"):
        raise HTTPException(403, "Request origin is not allowed.")


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(FRONTEND / "index.html")


@app.get("/{page}.html", include_in_schema=False)
def page_view(page: str):
    if page not in {"index", "login", "signup", "chatbot"}:
        raise HTTPException(404)
    return FileResponse(FRONTEND / f"{page}.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/signup", status_code=201)
def signup(details: Signup, request: Request):
    require_same_origin(request)
    accounts.create_user(details)
    return {"message": "Account created."}


@app.post("/login")
def login(details: Credentials, request: Request, response: Response):
    require_same_origin(request)
    token = accounts.create_session(details, request.cookies.get(accounts.COOKIE))
    response.set_cookie(
        accounts.COOKIE, token, max_age=accounts.SESSION_SECONDS, httponly=True,
        secure=request.url.scheme == "https", samesite="lax",
    )
    response.headers["Cache-Control"] = "no-store"
    return {"message": "Logged in."}


@app.post("/logout", status_code=204)
def logout(request: Request):
    require_same_origin(request)
    accounts.revoke_session(request.cookies.get(accounts.COOKIE))
    response = Response(status_code=204)
    response.delete_cookie(
        accounts.COOKIE, httponly=True, secure=request.url.scheme == "https", samesite="lax"
    )
    return response


@app.get("/session")
def session(request: Request, response: Response):
    email = accounts.session_email(request.cookies.get(accounts.COOKIE))
    response.headers["Cache-Control"] = "no-store"
    return {"email": email, "road_eta_available": road_eta_enabled()}


@app.post("/chat")
def chat(intake: SymptomIntake, request: Request, response: Response) -> IntakeResponse:
    require_same_origin(request)
    email = accounts.current_email(request.cookies.get(accounts.COOKIE))
    response.headers["Cache-Control"] = "no-store"
    return recommend(intake, allow_remote=email is not None)


@app.post("/care/nearby")
def nearby_care(search: NearbyRequest, request: Request, response: Response) -> NearbyResponse:
    require_same_origin(request)
    email = accounts.current_email(request.cookies.get(accounts.COOKIE))
    response.headers["Cache-Control"] = "no-store"
    try:
        result = find_nearby(search, allow_external=email is not None)
        return add_road_estimates(search, result) if email else result
    except NearbyUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
