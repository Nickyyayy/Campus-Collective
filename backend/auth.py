"""Local demo authentication and user profile/preferences endpoints.

NOTE: This module provides simplified local demo authentication for prototype testing.
It is NOT production identity management.
"""

import json
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.database import get_db
from backend.models import FoodPreference, StudentProfile, User
from backend.schemas import (
    DemoAccountSummary,
    DemoLoginRequest,
    DemoLoginResponse,
    FoodPreferencesOut,
    FoodPreferencesUpdate,
    StudentProfileOut,
    UserOut,
)

router = APIRouter(prefix="/api/v1", tags=["auth-and-users"])


def _parse_json_list(raw: Optional[str]) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return [str(item) for item in parsed]
    except json.JSONDecodeError:
        pass
    return []


def user_to_out(user: User) -> UserOut:
    """Convert ORM User + profile + preferences into UserOut schema."""
    profile_out = None
    if user.profile is not None:
        profile_out = StudentProfileOut(
            campus_name=user.profile.campus_name,
            year_section=user.profile.year_section,
            display_name=user.profile.display_name,
        )

    prefs = user.food_preferences
    prefs_out = FoodPreferencesOut(
        cuisine_preferences=_parse_json_list(prefs.cuisine_preferences) if prefs else [],
        dietary_tags=_parse_json_list(prefs.dietary_tags) if prefs else [],
        allergy_tags=_parse_json_list(prefs.allergy_tags) if prefs else [],
        dislikes=_parse_json_list(prefs.dislikes) if prefs else [],
        updated_at=prefs.updated_at if prefs else None,
    )

    return UserOut(
        id=user.id,
        username=user.username,
        name=user.name,
        email=user.email,
        profile=profile_out,
        food_preferences=prefs_out,
    )


def _extract_demo_user_id(
    x_demo_user_id: Optional[str],
    authorization: Optional[str],
) -> Optional[int]:
    if x_demo_user_id:
        try:
            return int(x_demo_user_id.strip())
        except ValueError:
            return None

    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
        if token.startswith("demo-user-"):
            try:
                return int(token.replace("demo-user-", "", 1))
            except ValueError:
                return None
    return None


def get_current_user(
    db: Session = Depends(get_db),
    x_demo_user_id: Optional[str] = Header(default=None, alias="X-Demo-User-Id"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
) -> User:
    """Resolve the currently logged-in demo user from demo headers."""
    user_id = _extract_demo_user_id(x_demo_user_id, authorization)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Demo session missing. Please log in with a demo account.",
        )

    stmt = (
        select(User)
        .options(joinedload(User.profile), joinedload(User.food_preferences))
        .where(User.id == user_id)
    )
    user = db.scalars(stmt).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Demo user not found.",
        )
    return user


@router.get("/users/demo-accounts", response_model=list[DemoAccountSummary])
def list_demo_accounts(db: Session = Depends(get_db)) -> list[DemoAccountSummary]:
    """List seeded demo student accounts for quick local sign-in."""
    stmt = (
        select(User)
        .options(joinedload(User.profile), joinedload(User.food_preferences))
        .order_by(User.id.asc())
    )
    users = db.scalars(stmt).all()
    summaries: list[DemoAccountSummary] = []
    for u in users:
        summaries.append(
            DemoAccountSummary(
                id=u.id,
                username=u.username,
                name=u.name,
                display_name=u.profile.display_name if u.profile else u.name,
                campus_name=u.profile.campus_name if u.profile else "Campus",
                year_section=u.profile.year_section if u.profile else None,
                dietary_tags=_parse_json_list(u.food_preferences.dietary_tags)
                if u.food_preferences
                else [],
                allergy_tags=_parse_json_list(u.food_preferences.allergy_tags)
                if u.food_preferences
                else [],
            )
        )
    return summaries


@router.post("/auth/demo-login", response_model=DemoLoginResponse)
def demo_login(payload: DemoLoginRequest, db: Session = Depends(get_db)) -> DemoLoginResponse:
    """Sign in using a seeded demo username or user_id."""
    if not payload.username and payload.user_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide either 'username' or 'user_id' for demo login.",
        )

    stmt = select(User).options(joinedload(User.profile), joinedload(User.food_preferences))
    if payload.user_id is not None:
        stmt = stmt.where(User.id == payload.user_id)
    else:
        stmt = stmt.where(User.username == payload.username.strip().lower())

    user = db.scalars(stmt).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Demo account not found. Run seed script or choose a listed demo student.",
        )

    return DemoLoginResponse(
        access_token=f"demo-user-{user.id}",
        token_type="demo-bearer",
        is_demo=True,
        user=user_to_out(user),
    )


@router.get("/users/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    """Return the current demo user, student profile, and food preferences."""
    return user_to_out(current_user)


@router.put("/users/preferences", response_model=UserOut)
def update_preferences(
    payload: FoodPreferencesUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserOut:
    """Update the current demo user's cuisine preferences, dietary tags, allergies, and dislikes."""
    prefs = current_user.food_preferences
    if prefs is None:
        prefs = FoodPreference(user_id=current_user.id)
        db.add(prefs)

    prefs.cuisine_preferences = json.dumps([s.strip() for s in payload.cuisine_preferences if s.strip()])
    prefs.dietary_tags = json.dumps([s.strip().upper() for s in payload.dietary_tags if s.strip()])
    prefs.allergy_tags = json.dumps([s.strip().upper() for s in payload.allergy_tags if s.strip()])
    prefs.dislikes = json.dumps([s.strip() for s in payload.dislikes if s.strip()])

    db.commit()

    refreshed = db.scalars(
        select(User)
        .options(joinedload(User.profile), joinedload(User.food_preferences))
        .where(User.id == current_user.id)
    ).first()
    assert refreshed is not None
    return user_to_out(refreshed)
