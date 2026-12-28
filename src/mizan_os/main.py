"""ASGI entrypoint: uvicorn mizan_os.main:app"""

from .api import create_app

app = create_app()
