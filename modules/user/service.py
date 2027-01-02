import logging
import os
import re
from io import BytesIO

from fastapi import HTTPException
from openpyxl import load_workbook
from pydantic import EmailStr, TypeAdapter, ValidationError
from pymongo.errors import DuplicateKeyError

from core.database import posts_collection, users_collection
from core.email_service import send_welcome_email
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

logger = logging.getLogger("uvicorn.error")
_email_adapter = TypeAdapter(EmailStr)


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


def bulk_add_users(file_bytes: bytes, filename: str) -> dict:
    if not filename.lower().endswith(".xlsx"):
        raise HTTPException(
            status_code=400,
            detail="Only .xlsx Excel files are supported"
        )

    if not file_bytes:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty"
        )

    try:
        workbook = load_workbook(BytesIO(file_bytes), data_only=True, read_only=True)
    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Invalid or corrupted .xlsx file"
        )

    try:
        sheet = workbook.active
        rows_iter = sheet.iter_rows(values_only=True)
        header_row = next(rows_iter, None)

        if not header_row:
            raise HTTPException(
                status_code=400,
                detail="Excel sheet is empty"
            )

        headers = {
            str(cell).strip().lower(): idx
            for idx, cell in enumerate(header_row)
            if cell is not None
        }

        if "name" not in headers or "email" not in headers:
            raise HTTPException(
                status_code=400,
                detail="Excel header row must contain 'name' and 'email' columns"
            )

        name_idx = headers["name"]
        email_idx = headers["email"]
        default_password = (
            os.getenv("DEFAULT_USER_PASSWORD", "test@123").strip() or "test@123"
        )

        created_users = []
        skipped = []
        email_failures = []
        seen_emails = set()
        email_sent_count = 0
        total_rows = 0

        for row_number, row in enumerate(rows_iter, start=2):
            if row is None or all(
                cell is None or str(cell).strip() == "" for cell in row
            ):
                continue

            total_rows += 1

            raw_name = row[name_idx] if name_idx < len(row) else None
            raw_email = row[email_idx] if email_idx < len(row) else None

            name = str(raw_name).strip() if raw_name is not None else ""
            email = str(raw_email).strip().lower() if raw_email is not None else ""

            if not name or len(name) > 50:
                skipped.append({
                    "row": row_number,
                    "email": email or None,
                    "reason": "Name is required and must be at most 50 characters"
                })
                continue

            try:
                email = str(_email_adapter.validate_python(email)).lower()
            except ValidationError:
                skipped.append({
                    "row": row_number,
                    "email": email or None,
                    "reason": "Invalid email address"
                })
                continue

            if email in seen_emails:
                skipped.append({
                    "row": row_number,
                    "email": email,
                    "reason": "Duplicate email in Excel file"
                })
                continue

            existing_user = users_collection.find_one({
                "email": {"$regex": f"^{re.escape(email)}$", "$options": "i"}
            })

            if existing_user:
                skipped.append({
                    "row": row_number,
                    "email": email,
                    "reason": "Email already exists"
                })
                continue

            seen_emails.add(email)

            new_user = user_document(
                name=name,
                email=email,
                password=hash_password(default_password),
                role="user",
                must_change_password=True
            )

            try:
                result = users_collection.insert_one(new_user)
            except DuplicateKeyError:
                skipped.append({
                    "row": row_number,
                    "email": email,
                    "reason": "Email already exists"
                })
                continue

            created_user = users_collection.find_one({"_id": result.inserted_id})
            created_users.append(user_response(created_user))

            try:
                send_welcome_email(email, name, default_password)
                email_sent_count += 1
            except Exception:
                logger.exception("Failed to send welcome email to %s", email)
                email_failures.append({
                    "row": row_number,
                    "email": email,
                    "reason": "User created, but failed to send welcome email"
                })

        return {
            "message": "Bulk user import completed",
            "total_rows": total_rows,
            "created_count": len(created_users),
            "skipped_count": len(skipped),
            "email_sent_count": email_sent_count,
            "created_users": created_users,
            "skipped": skipped,
            "email_failures": email_failures
        }
    finally:
        workbook.close()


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
        {
            "$set": {
                "password": new_hashed_password,
                "must_change_password": False
            }
        }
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







