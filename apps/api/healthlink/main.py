import json
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .platform.db import session
from .platform.browser import router
from .platform.access import router as access_router

app = FastAPI(title="Healthlink", version="1.0")
app.include_router(router)
app.include_router(access_router)


@app.middleware("http")
async def private_response(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


class Health(BaseModel):
    status: Literal["ok"] = "ok"


@app.get("/health/live")
def live() -> Health:
    return Health()


@app.get("/health/ready", responses={503: {"description": "Database unavailable"}})
def ready(db: Session = Depends(session)) -> Health:
    try:
        if db.scalar(text("select version_num from alembic_version")) == "0003":
            return Health()
    except SQLAlchemyError:
        pass
    raise HTTPException(503, "Service unavailable")


if __name__ == "__main__":
    print(json.dumps(app.openapi(), sort_keys=True))
