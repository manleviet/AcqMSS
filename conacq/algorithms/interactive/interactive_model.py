"""
Model for interactive (QuAcq) constraint acquisition.

Parallel to ConGenModel — stores bias data, delegates preparation
to InteractiveTaskPreparation, produces QuAcqTask.
"""

from typing import Dict, List, Optional, Tuple

from .quacq_task import QuAcqTask
from .interactive_task_preparation import InteractiveTaskPreparation
from conacq.bias.bias_io import BiasIO
from explanation.models.task_preparation import DescriptionProvider


class InteractiveModel:
    """Model for interactive learning, parallel to ConGenModel.

    Usage:
        model = InteractiveModel.from_bias('data/bias/model.json')
        model.prepare(oracle)
        task = model.task  # QuAcqTask with assumption IDs
    """

    def __init__(self) -> None:
        self.constraint_map: Dict[str, List[List[int]]] = {}
        self.negated_constraint_map: Dict[str, List[List[int]]] = {}
        self.variables: Dict[str, int] = {}
        self.use_incremental: bool = True
        self._task: Optional[QuAcqTask] = None
        self._description_provider: Optional[DescriptionProvider] = None

    @classmethod
    def from_bias(cls, bias_path: str, use_incremental: bool = True) -> 'InteractiveModel':
        """Build model from bias JSON file.

        Args:
            bias_path: Path to bias file (.json)
            use_incremental: Store incremental solver preference

        Returns:
            InteractiveModel ready for prepare()
        """
        bias = BiasIO.load_from_json(bias_path)
        model = cls()
        model.constraint_map = bias.to_constraint_map()
        model.variables = bias.feature_ids
        model.use_incremental = use_incremental
        return model

    @property
    def task(self) -> Optional[QuAcqTask]:
        """Get prepared QuAcqTask (None if prepare() not called)."""
        return self._task

    @property
    def description_provider(self) -> DescriptionProvider:
        """Get DescriptionProvider for resolving assumption IDs to names."""
        if self._description_provider is None:
            raise RuntimeError("Call prepare() first")
        return self._description_provider

    def prepare(self, oracle) -> QuAcqTask:
        """Assign assumption IDs and build QuAcqTask.

        Args:
            oracle: FeatureModelOracle for BG data and feature IDs

        Returns:
            Prepared QuAcqTask
        """
        preparation = InteractiveTaskPreparation()
        output = preparation.prepare(self, oracle)
        assert isinstance(output.task, QuAcqTask)
        self._task = output.task
        self._description_provider = output.description_provider
        return self._task

    def resolve_kb(self, kb_assumption_ids: List[int]) -> Tuple[List[str], List[List[int]]]:
        """Resolve assumption IDs to constraint names and raw clauses.

        Args:
            kb_assumption_ids: List of learned KB assumption IDs

        Returns:
            Tuple of (constraint_names, combined_clauses)
        """
        provider = self.description_provider
        names = [provider.get_description(aid) for aid in kb_assumption_ids]
        clauses = []
        for aid in kb_assumption_ids:
            name = provider.get_description(aid)
            if name in self.constraint_map:
                clauses.extend(self.constraint_map[name])
        return names, clauses
