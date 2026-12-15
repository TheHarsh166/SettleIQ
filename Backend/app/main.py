from fastapi import FastAPI

app = FastAPI(
    title="SettleIQ",
    description="AI-Powered Payment Reconciliation and Investigation Platform",
    version="1.0.0"
)


@app.get("/")
def root():
    return {
        "message": "Welcome to SettleIQ",
        "status": "running"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy"
    }