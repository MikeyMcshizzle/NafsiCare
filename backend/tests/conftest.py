import os

# FastAPI's test client calls itself "testserver". Set before the app is imported.
os.environ["ALLOWED_HOSTS_RAW"] = "testserver"
