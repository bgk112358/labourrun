from fastapi import APIRouter

from app.api.admin.endpoints import (
    activities,
    admins,
    auth,
    blacklist,
    buzzer,
    categories,
    checkins,
    content,
    dashboard,
    divination,
    english,
    files,
    forms,
    logs,
    lottery,
    messages,
    personality,
    registrations,
    relays,
    script_rooms,
    script_settings,
    scripts,
    surveys,
    thinking,
    users,
)

admin_router = APIRouter()
admin_router.include_router(auth.router)
admin_router.include_router(dashboard.router)
admin_router.include_router(categories.router)
admin_router.include_router(activities.router)
admin_router.include_router(activities.sessions_router)
admin_router.include_router(registrations.router)
admin_router.include_router(relays.router)
admin_router.include_router(personality.router)
admin_router.include_router(thinking.router)
admin_router.include_router(english.router)
admin_router.include_router(divination.router)
admin_router.include_router(buzzer.router)
admin_router.include_router(messages.router)
admin_router.include_router(checkins.router)
admin_router.include_router(users.router)
admin_router.include_router(blacklist.router)
admin_router.include_router(files.router)
admin_router.include_router(forms.router)
admin_router.include_router(content.router)
admin_router.include_router(lottery.router)
admin_router.include_router(scripts.router)
admin_router.include_router(script_rooms.router)
admin_router.include_router(script_settings.router)
admin_router.include_router(surveys.router)
admin_router.include_router(logs.router)
admin_router.include_router(admins.router)
