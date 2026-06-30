from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.db import get_db
from app.models.models import User, Settings
from app.schemas import schemas
from app.core import auth_helper

router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post("/login", response_model=schemas.Token)
async def login(login_data: schemas.UserLogin, db: AsyncSession = Depends(get_db)):
    """
    Log in with email and password.
    Auto-creates the user if it's the default 'guest@thursday.ai' email.
    """
    email = login_data.email.lower()
    query = select(User).where(User.email == email, User.is_deleted == False)
    result = await db.execute(query)
    user = result.scalars().first()
    
    # Auto-seed guest user if not found
    if not user and email == "guest@thursday.ai":
        user = User(
            email=email,
            hashed_password=auth_helper.get_password_hash("thursday"),
            full_name="Guest User",
            role="user"
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        
        # Auto-create settings
        settings_obj = Settings(user_id=user.id)
        db.add(settings_obj)
        await db.commit()
        await db.refresh(user)

    if not user or not auth_helper.verify_password(login_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
        
    access_token = auth_helper.create_access_token(
        data={"sub": str(user.id)}
    )
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user
    }

@router.post("/logout")
async def logout(current_user: User = Depends(auth_helper.get_current_user)):
    """
    Invalidates session (handled client-side by dropping the JWT).
    """
    return {"message": "Successfully logged out"}

@router.get("/me", response_model=schemas.UserResponse)
async def get_me(current_user: User = Depends(auth_helper.get_current_user)):
    """
    Returns the currently authenticated user.
    """
    return current_user
