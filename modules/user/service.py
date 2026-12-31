from fastapi import HTTPException
from pymongo.errors import DuplicateKeyError

from core.database import posts_collection, users_collection
from core.security import hash_password, verify_password
from core.utils import valid_object_id
from modules.user.models import (
    post_document,
    post_response,
    user_document,
    user_response,
)
from modules.user.schemas import (
    ChangePassword,
    PostCreate,
    ProfileUpdate,
    UserCreate,
    UserUpdate,
)


def add_user(user_data: UserCreate) -> dict:
    existing_user = users_collection.find_one({"email": user_data.email})

    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="Email already exists"
        )

    new_user = user_document(
        name=user_data.name,
        email=user_data.email,
        password=hash_password(user_data.password),
        role="user"
    )

    try:
        result = users_collection.insert_one(new_user)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=400,
            detail="Email already exists"
        )

    created_user = users_collection.find_one({"_id": result.inserted_id})

    return {
        "message": "User created successfully",
        "user": user_response(created_user)
    }


def get_all_users() -> dict:
    users = list(users_collection.find())

    return {
        "users": [user_response(user) for user in users]
    }


def update_user(user_id: str, user_data: UserUpdate) -> dict:
    object_id = valid_object_id(user_id)
    user = users_collection.find_one({"_id": object_id})

    if not user:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    if user["role"] == "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin account cannot be updated through this endpoint"
        )

    updates = user_data.model_dump(exclude_unset=True, exclude_none=True)

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="No update data provided"
        )

    if "email" in updates:
        existing = users_collection.find_one({
            "email": updates["email"],
            "_id": {"$ne": object_id}
        })
        if existing:
            raise HTTPException(
                status_code=400,
                detail="Email already exists"
            )

    if "password" in updates:
        updates["password"] = hash_password(updates["password"])

    try:
        users_collection.update_one({"_id": object_id}, {"$set": updates})
    except DuplicateKeyError:
        raise HTTPException(
            status_code=400,
            detail="Email already exists"
        )

    updated_user = users_collection.find_one({"_id": object_id})

    return {
        "message": "User updated successfully",
        "user": user_response(updated_user)
    }


def delete_user(user_id: str) -> dict:
    object_id = valid_object_id(user_id)
    user = users_collection.find_one({"_id": object_id})

    if not user:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    if user["role"] == "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin account cannot be deleted"
        )

    posts_collection.delete_many({"user_id": object_id})
    users_collection.delete_one({"_id": object_id})

    return {
        "message": "User deleted successfully"
    }


def update_profile(profile_data: UserUpdate, current_user: dict) -> dict:
    updates = profile_data.model_dump(exclude_unset=True, exclude_none=True)

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="No update data provided"
        )

    if "email" in updates:
        existing = users_collection.find_one({
            "email": updates["email"],
            "_id": {"$ne": current_user["_id"]}
        })
        if existing:
            raise HTTPException(
                status_code=400,
                detail="Email already exists"
            )

    if "password" in updates:
        updates["password"] = hash_password(updates["password"])

    try:
        users_collection.update_one(
            {"_id": current_user["_id"]},
            {"$set": updates}
        )
    except DuplicateKeyError:
        raise HTTPException(
            status_code=400,
            detail="Email already exists"
        )

    updated_user = users_collection.find_one({"_id": current_user["_id"]})

    return {
        "message": "Profile updated successfully",
        "user": user_response(updated_user)
    }


def update_my_profile(profile_data: ProfileUpdate, current_user: dict) -> dict:
    updates = profile_data.model_dump(exclude_unset=True, exclude_none=True)

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="No update data provided"
        )

    if "email" in updates:
        existing = users_collection.find_one({
            "email": updates["email"],
            "_id": {"$ne": current_user["_id"]}
        })
        if existing:
            raise HTTPException(
                status_code=400,
                detail="Email already exists"
            )

    try:
        users_collection.update_one(
            {"_id": current_user["_id"]},
            {"$set": updates}
        )
    except DuplicateKeyError:
        raise HTTPException(
            status_code=400,
            detail="Email already exists"
        )

    updated_user = users_collection.find_one({"_id": current_user["_id"]})

    return {
        "message": "Profile updated successfully",
        "user": user_response(updated_user)
    }


def delete_my_profile(current_user: dict) -> dict:
    user_id = current_user["_id"]

    posts_collection.delete_many({"user_id": user_id})
    users_collection.delete_one({"_id": user_id})

    return {
        "message": "Your account and posts have been deleted successfully"
    }


def change_password(password_data: ChangePassword, current_user: dict) -> dict:
    if not verify_password(password_data.old_password, current_user["password"]):
        raise HTTPException(
            status_code=400,
            detail="Old password is incorrect"
        )

    new_hashed_password = hash_password(password_data.new_password)

    users_collection.update_one(
        {"_id": current_user["_id"]},
        {"$set": {"password": new_hashed_password}}
    )

    return {
        "message": "Password changed successfully"
    }


def create_post(post_data: PostCreate, current_user: dict) -> dict:
    new_post = post_document(
        title=post_data.title,
        description=post_data.description,
        user_id=current_user["_id"]
    )

    result = posts_collection.insert_one(new_post)
    created_post = posts_collection.find_one({"_id": result.inserted_id})

    return {
        "message": "Post created successfully",
        "post": post_response(created_post)
    }


def get_my_posts(current_user: dict) -> dict:
    posts = list(posts_collection.find({"user_id": current_user["_id"]}))

    return {
        "message": "Your posts fetched successfully",
        "posts": [post_response(post) for post in posts]
    }







