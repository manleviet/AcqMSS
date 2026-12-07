"""Cross-repo check: conacq's KBModel satisfies the framework's KBProtocol.

The framework-only encoding tests (free functions + AssignmentAssumptionMap) live
in ../explanation/tests/test_encoding.py; only the check that needs both packages
present stays here.
"""
from explanation.models.kb_protocol import KBProtocol
from conacq.kb_model import KBModel


def test_kbmodel_catalog_and_protocol():
    # The name↔id catalog is exposed as plain dicts (no runtime read-only view —
    # ADR-0007); KBProtocol keeps the read-only guarantee at the type level.
    class _KB(KBModel):
        def __init__(self):
            super().__init__()
            self.name_to_id = {"a": 1}
            self.id_to_name = {1: "a"}
            self.next_available_id = 5

    kb = _KB()
    assert kb.name_to_id == {"a": 1}
    assert kb.id_to_name == {1: "a"}
    assert isinstance(kb, KBProtocol)  # a plain-dict model still satisfies KBProtocol
