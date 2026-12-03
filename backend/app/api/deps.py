from typing import Annotated

from fastapi import Depends, Query


class Pagination:
    def __init__(
        self,
        page: Annotated[int, Query(ge=1)] = 1,
        size: Annotated[int, Query(ge=1, le=100)] = 10,
    ):
        self.page, self.size = page, size


PageParams = Annotated[Pagination, Depends()]
