import os
from pathlib import Path

import certifi
from dotenv import load_dotenv
from pymongo import MongoClient

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

MONGODB_URL = os.getenv("MONGODB_URL")
DATABASE_NAME = os.getenv("DATABASE_NAME")

if not MONGODB_URL:
    raise ValueError("MONGODB_URL is missing")

if not DATABASE_NAME:
    raise ValueError("DATABASE_NAME is missing")

client = MongoClient(
    MONGODB_URL,
    tlsCAFile=certifi.where(),
    serverSelectionTimeoutMS=10000,
    tz_aware=True
)

database = client[DATABASE_NAME]

users_collection = database["users"]
posts_collection = database["posts"]
password_resets_collection = database["password_resets"]


def get_database():
    return database


def get_users_collection():
    return users_collection
