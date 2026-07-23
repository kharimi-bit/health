"""Обёртка над Supabase. Бот работает service_role-ключом и обходит RLS,
поэтому сам отвечает за изоляцию: везде фильтрует по user_id профиля,
найденного по telegram_id. Это тот же контракт, что RLS даст сайту потом."""

from __future__ import annotations  # аннотации-строки → синтаксис X | None работает и на Python 3.9

import os
from datetime import date, datetime

from supabase import create_client, Client

_client: Client | None = None


def sb() -> Client:
    global _client
    if _client is None:
        url = os.environ["SUPABASE_URL"]
        key = os.environ["SUPABASE_SERVICE_KEY"]  # service_role, только на сервере!
        _client = create_client(url, key)
    return _client


# --- Профиль -------------------------------------------------
def get_or_create_profile(telegram_id: int, name: str | None) -> str:
    """Возвращает profiles.id по telegram_id, создавая профиль при первом контакте."""
    res = sb().table("profiles").select("id").eq("telegram_id", telegram_id).execute()
    if res.data:
        return res.data[0]["id"]
    created = (
        sb().table("profiles")
        .insert({"telegram_id": telegram_id, "name": name})
        .execute()
    )
    return created.data[0]["id"]


# --- Запись данных -------------------------------------------
def add_workout(user_id: str, wtype: str, title: str, details: str) -> None:
    sb().table("workouts").insert(
        {"user_id": user_id, "type": wtype, "title": title, "details": details}
    ).execute()


def add_meal(user_id: str, meal_type: str, description: str) -> None:
    sb().table("meals").insert(
        {"user_id": user_id, "meal_type": meal_type, "description": description}
    ).execute()


def add_sleep(user_id: str, night: float, day: float, quality: int | None) -> None:
    sb().table("sleep").insert(
        {"user_id": user_id, "night_hours": night, "day_hours": day, "quality": quality}
    ).execute()


def add_photo(user_id: str, category: str, storage_path: str) -> None:
    sb().table("photos").insert(
        {"user_id": user_id, "category": category, "storage_path": storage_path}
    ).execute()


def upload_photo_bytes(user_id: str, data: bytes) -> str:
    """Кладёт фото в приватный бакет, путь = <user_id>/<timestamp>.jpg. Возвращает путь."""
    path = f"{user_id}/{datetime.now():%Y-%m-%d_%H%M%S}.jpg"
    sb().storage.from_("progress-photos").upload(
        path, data, {"content-type": "image/jpeg"}
    )
    return path


# --- Статистика ----------------------------------------------
def workout_stats(user_id: str) -> dict:
    res = sb().table("workouts").select("type").eq("user_id", user_id).execute()
    rows = res.data or []
    total = len(rows)
    football = sum(1 for r in rows if r["type"] == "football")
    padel = sum(1 for r in rows if r["type"] == "padel")
    # функциональные учитываются как силовые — как в исходном дневнике
    strength = total - football - padel
    return {"total": total, "strength": strength, "football": football, "padel": padel}
