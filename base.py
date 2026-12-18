from dataclasses import dataclass, field
from typing import Any

@dataclass
class ConnectorResult:
    provider: str
    status: str  # success, partial, unavailable, error
    records: int = 0
    message: str = ""
    details: dict[str, Any] = field(default_factory=dict)
    data: list[dict[str, Any]] = field(default_factory=list)

class BaseConnector:
    provider = "base"
    def run(self, **kwargs) -> ConnectorResult:
        raise NotImplementedError
