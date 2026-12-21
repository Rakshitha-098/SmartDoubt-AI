import os
import re
import sqlite3

from flask import Flask, render_template, request, redirect, url_for, session # type: ignore
from database import create_database

from sklearn.feature_extraction.text import TfidfVectorizer # type: ignore
from sklearn.pipeline import FeatureUnion # type: ignore
from sklearn.cluster import KMeans # type: ignore
from sklearn.metrics import silhouette_score # type: ignore


app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "change-this-to-a-long-random-secret"
)

faculty_username = os.environ.get("FACULTY_USERNAME", "faculty")
faculty_password = os.environ.get("FACULTY_PASSWORD", "Faculty@123")


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "students.db")

create_database(DB_PATH)


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# Keep your existing route functions and ML logic here,
# making sure to use the corrected url_for calls.
