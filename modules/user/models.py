from bson import ObjectId


def user_document(name: str, email: str, password: str, role: str = "user") -> dict:
    return {
        "name": name,
        "email": email,
        "password": password,
        "role": role
    }


def post_document(title: str, description: str, user_id) -> dict:
    return {
        "title": title,
        "description": description,
        "user_id": ObjectId(user_id)
    }


def user_response(user: dict) -> dict:
    return {
        "id": str(user["_id"]),
        "name": user["name"],
        "email": user["email"],
        "role": user["role"]
    }


def post_response(post: dict) -> dict:
    return {
        "id": str(post["_id"]),
        "title": post["title"],
        "description": post["description"],
        "user_id": str(post["user_id"])
    }
