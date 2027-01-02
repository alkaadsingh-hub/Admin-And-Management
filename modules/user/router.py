from fastapi import APIRouter, Depends, File, UploadFile

from modules.auth.dependencies import get_current_admin, get_current_user
from modules.user import service
from modules.user.models import user_response
from modules.user.schemas import (
    ChangePassword,
    PostCreate,
    ProfileUpdate,
    UserCreate,
    UserUpdate,
)

admin_router = APIRouter(prefix="/admin", tags=["Admin"])
user_router = APIRouter(prefix="/user", tags=["User"])


# ----------------------------------
# ADMIN - USER MANAGEMENT
# ----------------------------------

@admin_router.post("/add-user", status_code=201)
def add_user(user_data: UserCreate, admin=Depends(get_current_admin)):
    return service.add_user(user_data)


@admin_router.post("/bulk-add-users", status_code=201)
async def bulk_add_users(
    file: UploadFile = File(...),
    admin=Depends(get_current_admin)
):
    file_bytes = await file.read()
    return service.bulk_add_users(file_bytes, file.filename or "")


@admin_router.get("/get-all-users")
def get_all_users(admin=Depends(get_current_admin)):
    return service.get_all_users()


@admin_router.put("/update-user/{user_id}")
def update_user(
    user_id: str,
    user_data: UserUpdate,
    admin=Depends(get_current_admin)
):
    return service.update_user(user_id, user_data)


@admin_router.delete("/delete-user/{user_id}")
def delete_user(user_id: str, admin=Depends(get_current_admin)):
    return service.delete_user(user_id)


# ----------------------------------
# USER - PROFILE & ACCOUNT
# ----------------------------------

@user_router.get("/get-profile")
def get_profile(current_user=Depends(get_current_user)):
    return user_response(current_user)


@user_router.put("/update-profile")
def update_profile(
    profile_data: UserUpdate,
    current_user=Depends(get_current_user)
):
    return service.update_profile(profile_data, current_user)


@user_router.get("/get-my-profile")
def get_my_profile(current_user=Depends(get_current_user)):
    return user_response(current_user)


@user_router.put("/update-my-profile")
def update_my_profile(
    profile_data: ProfileUpdate,
    current_user=Depends(get_current_user)
):
    return service.update_my_profile(profile_data, current_user)


@user_router.delete("/delete-my-profile")
def delete_my_profile(current_user=Depends(get_current_user)):
    return service.delete_my_profile(current_user)


@user_router.put("/change-password")
def change_password(
    password_data: ChangePassword,
    current_user=Depends(get_current_user)
):
    return service.change_password(password_data, current_user)


# ----------------------------------
# USER - POSTS
# ----------------------------------

@user_router.post("/create-post", status_code=201)
def create_post(
    post_data: PostCreate,
    current_user=Depends(get_current_user)
):
    return service.create_post(post_data, current_user)


@user_router.get("/get-my-posts")
def get_my_posts(current_user=Depends(get_current_user)):
    return service.get_my_posts(current_user)


router = APIRouter()
router.include_router(admin_router)
router.include_router(user_router)
