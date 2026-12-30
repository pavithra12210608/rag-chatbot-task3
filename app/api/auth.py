import logging
import uuid
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
)
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models import User
from app.schemas.auth import (
    UserRegister,
    UserResponse,
    TokenResponse,
    ProfileUpdate,
    PasswordUpdate,
)
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
)

logger = logging.getLogger("rag-chatbot.auth")

router = APIRouter(prefix="/auth", tags=["Authentication"])

PROFILE_PICTURE_DIR = settings.profile_picture_dir
MAX_PROFILE_PICTURE_SIZE = settings.max_profile_picture_size_bytes

ALLOWED_IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}


def _matches_image_signature(header: bytes, content_type: str) -> bool:
    """Check the file's real bytes, not only the client-supplied type."""
    if content_type == "image/jpeg":
        return header.startswith(b"\xff\xd8\xff")

    if content_type == "image/png":
        return header.startswith(b"\x89PNG\r\n\x1a\n")

    if content_type == "image/webp":
        return (
            len(header) >= 12
            and header[:4] == b"RIFF"
            and header[8:12] == b"WEBP"
        )

    return False


def _delete_old_profile_picture(old_path: str | None) -> None:
    """Remove a replaced picture, but only if it lives in the picture folder."""
    if not old_path:
        return

    try:
        old = Path(old_path).resolve()
        folder = PROFILE_PICTURE_DIR.resolve()

        if folder in old.parents and old.is_file():
            old.unlink()
    except OSError:
        logger.warning("Could not delete the replaced profile picture.")


# Register a new user
@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_user(
    data: UserRegister,
    db: Session = Depends(get_db),
):
    email = str(data.email).strip().lower()

    existing_user = (
        db.query(User)
        .filter(User.email == email)
        .first()
    )

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    user = User(
        name=data.name.strip(),
        email=email,
        password_hash=hash_password(data.password),
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return user


# Login and generate a JWT access token
@router.post("/login", response_model=TokenResponse)
def login_user(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    email = form_data.username.strip().lower()

    user = (
        db.query(User)
        .filter(User.email == email)
        .first()
    )

    if not user or not verify_password(
        form_data.password,
        user.password_hash,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(user.id)

    return {
        "access_token": token,
        "token_type": "bearer",
    }


# Get the current user's profile
@router.get("/me", response_model=UserResponse)
def get_my_profile(
    current_user: User = Depends(get_current_user),
):
    return current_user


# Update the current user's name
@router.patch("/me", response_model=UserResponse)
def update_my_profile(
    data: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    name = data.name.strip()

    if not name:
        raise HTTPException(
            status_code=422,
            detail="Name cannot be empty",
        )

    current_user.name = name
    db.commit()
    db.refresh(current_user)

    return current_user


# Change the current user's password
@router.patch("/me/password")
def update_my_password(
    data: PasswordUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(
        data.current_password,
        current_user.password_hash,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )

    if data.current_password == data.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from the current password",
        )

    current_user.password_hash = hash_password(data.new_password)
    db.commit()

    return {"message": "Password updated successfully"}


# Upload or replace the current user's profile picture
@router.post("/me/profile-picture")
async def upload_profile_picture(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    extension = ALLOWED_IMAGE_TYPES.get(file.content_type or "")

    if extension is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only JPEG, PNG, and WebP images are allowed",
        )

    PROFILE_PICTURE_DIR.mkdir(parents=True, exist_ok=True)

    filename = f"user_{current_user.id}_{uuid.uuid4().hex}{extension}"
    file_path = PROFILE_PICTURE_DIR / filename
    size = 0
    old_path = current_user.profile_picture_path

    try:
        with file_path.open("wb") as destination:
            while True:
                chunk = await file.read(64 * 1024)

                if not chunk:
                    break

                if size == 0 and not _matches_image_signature(
                    chunk[:12], file.content_type or ""
                ):
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=(
                            "The file content is not a valid JPEG, PNG "
                            "or WebP image"
                        ),
                    )

                size += len(chunk)

                if size > MAX_PROFILE_PICTURE_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail=(
                            "Profile picture must be "
                            f"{settings.max_profile_picture_size_mb} MB or smaller"
                        ),
                    )

                destination.write(chunk)

        if size == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The uploaded image is empty",
            )

        # Store the relative path in MySQL.
        current_user.profile_picture_path = file_path.as_posix()
        db.commit()
        db.refresh(current_user)

    except Exception:
        if file_path.exists():
            file_path.unlink()
        raise

    finally:
        await file.close()

    if old_path != current_user.profile_picture_path:
        _delete_old_profile_picture(old_path)

    return {
        "message": "Profile picture uploaded successfully",
        "profile_picture_path": current_user.profile_picture_path,
    }
