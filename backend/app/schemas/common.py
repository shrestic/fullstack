from typing import Any, Dict, Generic, List, Optional, TypeVar, Union
from pydantic import BaseModel, Field
from datetime import datetime

T = TypeVar('T')

class PaginatedResponse(BaseModel, Generic[T]):
    """
    Generic paginated response schema.
    
    This schema is used for API responses that return paginated lists of items.
    """
    items: List[T]
    total: int
    page: int
    size: int
    pages: int