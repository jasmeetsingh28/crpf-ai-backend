from fastapi import FastAPI
import audit_service
import temporal_service
import weight_service
import consistency_service
import ambiguity_service
# --- NEW SERVICES ---
import verification_service
import blacklist_service
import collusion_service
import export_service

app = FastAPI(
    title="CRPF Tender Evaluation API - Complete Sandbox",
    description="Modular endpoints for all quick wins and mockable differentiators."
)

# Existing Quick Wins
app.include_router(audit_service.router)
app.include_router(temporal_service.router)
app.include_router(weight_service.router)
app.include_router(consistency_service.router)
app.include_router(ambiguity_service.router)

# New Mockable Features
app.include_router(verification_service.router)
app.include_router(blacklist_service.router)
app.include_router(collusion_service.router)
app.include_router(export_service.router)