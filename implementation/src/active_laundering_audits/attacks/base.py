"""Attack interface. Every laundering operator, filter and adaptive attacker implements it.

Attacks run only on local text, local models or simulators. Provider-backed operators
export request queues for an approved offline run; they never call a network service
from this package.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

from ..threat_model import ThreatModel


class LaunderingOperator(ABC):
    """L: document -> document, with ``""`` meaning deletion (L(x) = empty set; Sec. 3)."""

    name: str = "operator"
    version: str = "unversioned"

    def __init__(self, threat_model: ThreatModel | None = None) -> None:
        self.threat_model = threat_model or ThreatModel()
        if not self.threat_model.allows(self.name):
            raise PermissionError(f"Threat model does not allow operation '{self.name}'")

    @abstractmethod
    def rewrite(self, text: str, language: str, doc_id: str = "") -> str:
        """Return the laundered document; must not depend on any private registry field."""


class IdentityOperator(LaunderingOperator):
    """Unlaundered arm (original-trained arm, Sec. 3)."""

    name = "identity"
    version = "identity-v1"

    def __init__(self, threat_model: ThreatModel | None = None) -> None:  # identity always allowed
        self.threat_model = threat_model or ThreatModel()

    def rewrite(self, text: str, language: str, doc_id: str = "") -> str:
        return text
