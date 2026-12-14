import json
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .platform.db import current_revision, session
from .platform.browser import router
from .platform.access import router as access_router
from .modules.people.router import router as people_router
from .modules.care.router import router as care_router
from .modules.readings.router import router as readings_router
from .modules.assist.router import router as assist_router
from .modules.research.router import router as research_router
from .modules.operations.router import router as operations_router
from .modules.plans.router import router as plans_router
from .modules.inbox.router import router as inbox_router
from .modules.visits.router import router as visits_router

app = FastAPI(title="Healthlink", version="1.0")
app.include_router(router)
app.include_router(access_router)
app.include_router(people_router)
app.include_router(care_router)
app.include_router(readings_router)
app.include_router(assist_router)
app.include_router(research_router)
app.include_router(operations_router)
app.include_router(plans_router)
app.include_router(inbox_router)
app.include_router(visits_router)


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
        if current_revision(db) == "0012":
            return Health()
    except SQLAlchemyError:
        pass
    raise HTTPException(503, "Service unavailable")


if __name__ == "__main__":
    print(json.dumps(app.openapi(), sort_keys=True))
