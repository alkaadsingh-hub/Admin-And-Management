from bson import ObjectId
from fastapi import HTTPException


def valid_object_id(user_id: str) -> ObjectId:
    if not ObjectId.is_valid(user_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid user ID"
        )

    return ObjectId(user_id)
