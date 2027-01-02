from fastapi import APIRouter

from app.api.v1.endpoints import (
    activities,
    auth,
    buzzer,
    divination,
    english,
    files,
    health,
    home,
    messages,
    personality,
    registrations,
    relays,
    script_rooms,
    scripts,
    surveys,
    thinking,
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
api_router.include_router(personality.router)
api_router.include_router(thinking.router)
api_router.include_router(english.router)
api_router.include_router(divination.router)
api_router.include_router(buzzer.router)
