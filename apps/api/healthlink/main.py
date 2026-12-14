import json
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .platform.db import session

app = FastAPI(title="Healthlink", version="1.0")


class Health(BaseModel):
    status: Literal["ok"] = "ok"


@app.get("/health/live")
def live() -> Health:
    return Health()


@app.get("/health/ready", responses={503: {"description": "Database unavailable"}})
def ready(db: Session = Depends(session)) -> Health:
    try:
        if db.scalar(text("select version_num from alembic_version")) == "0001":
            return Health()
    except SQLAlchemyError:
        pass
    raise HTTPException(503, "Service unavailable")


if __name__ == "__main__":
    print(json.dumps(app.openapi(), sort_keys=True))
