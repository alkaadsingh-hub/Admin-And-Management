import os
from contextlib import asynccontextmanager

from fastapi import FastAPI

from core.database import password_resets_collection, users_collection
from core.security import hash_password
from modules.auth.router import router as auth_router
from modules.user.models import user_document
from modules.user.router import router as user_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    users_collection.create_index("email", unique=True)
    password_resets_collection.create_index("email", unique=True)
    password_resets_collection.create_index("expires_at", expireAfterSeconds=0)

    admin_email = os.getenv("ADMIN_EMAIL", "admin@gmail.com")
    admin_password = os.getenv("ADMIN_PASSWORD", "Adminabc")
    admin_name = os.getenv("ADMIN_NAME", "Admin")

    admin = users_collection.find_one({"email": admin_email})

    if not admin:
        new_admin = user_document(
            name=admin_name,
            email=admin_email,
            password=hash_password(admin_password),
            role="admin"
        )
        users_collection.insert_one(new_admin)

    yield


app = FastAPI(
    title="User Management Backend",
    lifespan=lifespan
)

app.include_router(auth_router)
app.include_router(user_router)


@app.get("/")
def home():
    return {"message": "User Management API is running"}








       






