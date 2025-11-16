from abc import ABC, abstractmethod
from typing import Callable

import pandas as pd

from sampler_lib.sampling.models import ServiceOperationQPS
from sampler_lib.storage.base import Storage


class AdaptionStrategy(ABC):

    def __init__(self, storage: Storage,
                 min_sampling_probability: float,
                 initial_sampling_probability: float):
        """
        :param storage: The trace storage to use.
        :param min_sampling_probability: The minimum sampling probability for an operation.
        :param initial_sampling_probability: The initial sampling probability for unseen operations.
        """
        self._storage = storage
        self._min_sampling_probability = min_sampling_probability
        self._initial_sampling_probability = initial_sampling_probability

    @abstractmethod
    def compute_probabilities(self, start_time_s: int, end_time_s: int, qps: ServiceOperationQPS) -> pd.DataFrame:
        pass

    @staticmethod
    def _invoke_for_each_operation_in_qps(qps: ServiceOperationQPS, probability_fn: Callable, probability_fn_params: dict) -> pd.DataFrame:
        rows = []
        for svc, op_qps in qps.items():
            for op, qps in op_qps.items():
                probability = probability_fn(service=svc,
                                             operation=op,
                                             current_qps=qps,
                                             **probability_fn_params)
                rows.append({
                    'service': svc,
                    'operation': op,
                    'probability': probability,
                })

        return pd.DataFrame(rows)

    @abstractmethod
    def name(self):
        pass
