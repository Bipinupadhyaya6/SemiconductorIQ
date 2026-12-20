from fastapi import FastAPI

app = FastAPI(
    title="SemiconductorIQ API",
    description="Backend API for semiconductor manufacturing quality prediction.",
    version="0.1.0",
)


@app.get("/health", tags=["Health"])
def health_check():
    """Service liveness check. Does not imply a trained model or dataset is available."""
    return {"status": "ok"}
