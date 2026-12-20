from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.v1.analytics import router as analytics_router
from app.api.v1.exceptions import router as exceptions_router
from app.api.v1.gateway_transactions import router as gateway_transactions_router
from app.api.v1.investigations import router as investigations_router
from app.api.v1.payments import router as payments_router
from app.api.v1.payu import router as payu_router
from app.api.v1.policies import router as policies_router
from app.api.v1.reconciliation import router as reconciliation_router
from app.api.v1.refunds import router as refunds_router
from app.api.v1.settlements import router as settlements_router
from app.db.session import get_db

app = FastAPI(
    title="SettleIQ",
    description="AI-Powered Payment Reconciliation and Investigation Platform",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(payments_router, prefix="/api/v1")
app.include_router(gateway_transactions_router, prefix="/api/v1")
app.include_router(payu_router, prefix="/api/v1")
app.include_router(policies_router, prefix="/api/v1")
app.include_router(refunds_router, prefix="/api/v1")
app.include_router(settlements_router, prefix="/api/v1")
app.include_router(reconciliation_router, prefix="/api/v1")
app.include_router(exceptions_router, prefix="/api/v1")
app.include_router(investigations_router, prefix="/api/v1")
app.include_router(analytics_router, prefix="/api/v1")


@app.get("/")
def root() -> dict[str, str]:
    return {
        "message": "Welcome to SettleIQ",
        "status": "running",
    }


@app.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "healthy",
    }


@app.get("/health/db")
def health_db(db: Session = Depends(get_db)) -> dict[str, str]:
    try:
        db.execute(text("SELECT 1"))
        return {"status": "healthy", "database": "connected"}
    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed",
        )



@app.get("/health/db")
def health_db(db: Session = Depends(get_db)) -> dict[str, str]:
    try:
        db.execute(text("SELECT 1"))
        return {"status": "healthy", "database": "connected"}
    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed",
        )