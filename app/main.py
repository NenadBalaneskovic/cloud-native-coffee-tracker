import logging
from contextlib import asynccontextmanager
from typing import List

from fastapi import FastAPI, HTTPException, status
from prometheus_client import Counter, Summary
from prometheus_fastapi_instrumentator import Instrumentator

from database import get_connection, init_db
from models import CoffeeCreate, CoffeeResponse

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger("coffee-tracker.api")

COFFEE_TASTINGS_LOGGED = Counter(
    name="coffee_tastings_logged_total",
    documentation="Total coffee tasting entries created",
)

COFFEE_LOGS_CREATED = Counter(
    name="coffee_logs_created_total",
    documentation="Total number of coffee tastings logged, labeled by brew method and roastery",
    labelnames=["brew_method", "roastery"],
)

COFFEE_RATING_SUMMARY = Summary(
    name="coffee_rating_score",
    documentation="Distribution and average of coffee tasting ratings (1 to 5)",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Cloud-Native Coffee Tracker API",
    description="Zero-to-GitOps learning application running on Fedora, Minikube, Crossplane, and ArgoCD.",
    version="1.0.0",
    lifespan=lifespan,
)

Instrumentator(
    should_group_status_codes=False,
    excluded_handlers=["/metrics", "/healthz", "/health"],
).instrument(app).expose(app, endpoint="/metrics", include_in_schema=True)


@app.get("/health", tags=["Operations"])
@app.get("/healthz", tags=["Operations"])
def health_check():
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1;")
        return {"status": "healthy", "database": "connected"}
    except Exception as exc:
        logger.error(f"Health check failed: {exc}")
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database unavailable")


@app.get("/", tags=["General"])
def root():
    return {"application": "Cloud-Native Coffee Tracker", "version": "1.0.0", "docs_url": "/docs", "metrics_url": "/metrics"}


@app.post("/coffees", response_model=CoffeeResponse, status_code=status.HTTP_201_CREATED, tags=["Coffee Logs"])
def create_coffee_log(entry: CoffeeCreate):
    notes_value = entry.tasting_notes or entry.notes
    insert_sql = """
        INSERT INTO coffee_logs (bean_name, roastery, origin_country, brew_method, rating, tasting_notes)
        VALUES (%s, %s, %s, %s, %s, %s)
        RETURNING id, bean_name, roastery, origin_country, brew_method, rating, tasting_notes, created_at;
    """
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(insert_sql, (entry.bean_name, entry.roastery, entry.origin_country, entry.brew_method, entry.rating, notes_value))
                new_row = cur.fetchone()
            conn.commit()
        COFFEE_TASTINGS_LOGGED.inc()
        COFFEE_LOGS_CREATED.labels(brew_method=entry.brew_method, roastery=entry.roastery).inc()
        COFFEE_RATING_SUMMARY.observe(entry.rating)
        return new_row
    except Exception as exc:
        logger.error(f"Failed to insert coffee log: {exc}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to persist coffee tasting.")


@app.get("/coffees", response_model=List[CoffeeResponse], tags=["Coffee Logs"])
def list_coffee_logs(limit: int = 50):
    select_sql = """
        SELECT id, bean_name, roastery, origin_country, brew_method, rating, tasting_notes, created_at
        FROM coffee_logs ORDER BY created_at DESC LIMIT %s;
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(select_sql, (limit,))
            return cur.fetchall()


@app.get("/coffees/{coffee_id}", response_model=CoffeeResponse, tags=["Coffee Logs"])
def get_coffee_log(coffee_id: int):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM coffee_logs WHERE id = %s;", (coffee_id,))
            row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Coffee log not found")
    return row
