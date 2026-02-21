"""
Shared in-memory job store.
In a future SaaS version, replace with Redis or a database.
"""
from typing import Dict, Any

jobs: Dict[str, Dict[str, Any]] = {}
