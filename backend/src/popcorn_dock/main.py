"""ASGI entry point for the Popcorn Dock API."""

from popcorn_dock.api.app import create_app

app = create_app()
