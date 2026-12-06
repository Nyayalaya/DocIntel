"""Documents sub-routers exported for /api/v1/documents registration."""

from docintel.presentation.api.v1.documents import ingestion_routes, query_routes

ingestion_router = ingestion_routes.router
query_router = query_routes.router
