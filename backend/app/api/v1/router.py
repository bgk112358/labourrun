from fastapi import APIRouter

from app.api.v1.endpoints import (
    activities,
    auth,
    files,
    health,
    home,
    messages,
    registrations,
    relays,
    script_rooms,
    scripts,
    surveys,
    users,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(files.router)
api_router.include_router(home.router)
api_router.include_router(activities.router)
api_router.include_router(messages.router)
api_router.include_router(registrations.router)
api_router.include_router(scripts.router)
api_router.include_router(script_rooms.router)
api_router.include_router(surveys.router)
api_router.include_router(relays.router)
