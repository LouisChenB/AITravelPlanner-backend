from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.routes import (
    agent,
    auth,
    collaboration,
    expenses,
    exports,
    health,
    imports,
    itinerary,
    maps,
    speech,
    trips,
    users,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(trips.router, prefix="/trips", tags=["trips"])
api_router.include_router(itinerary.router, tags=["itinerary"])
api_router.include_router(agent.router, prefix="/agent", tags=["agent"])
api_router.include_router(expenses.router, tags=["expenses"])
api_router.include_router(imports.router, tags=["imports"])
api_router.include_router(maps.router, prefix="/maps", tags=["maps"])
api_router.include_router(speech.router, prefix="/speech", tags=["speech"])
api_router.include_router(collaboration.router, tags=["collaboration"])
api_router.include_router(exports.router, tags=["exports"])
