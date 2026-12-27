"""Whom a photo or a quote is owed to, shown where a client has room for it."""

from pydantic import BaseModel


class Credit(BaseModel):
    name: str              # who made it, or where it was found
    url: str               # its page there
    license: str = ""
    license_url: str = ""
