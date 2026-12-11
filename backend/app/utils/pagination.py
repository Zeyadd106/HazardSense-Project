import math
from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PageParams:
    def __init__(self, page: int = 1, page_size: int = 25):
        self.page = max(1, page)
        self.page_size = min(max(1, page_size), 200)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    pages: int = Field(default=0)


def paginate(items: list[T], total: int, params: PageParams) -> Page[T]:
    return Page(
        items=items,
        total=total,
        page=params.page,
        page_size=params.page_size,
        pages=math.ceil(total / params.page_size) if total else 0,
    )


def new_id(prefix: str) -> str:
    import secrets
    import time

    return f"{prefix}-{int(time.time() * 1000):x}{secrets.token_hex(3).upper()}"
