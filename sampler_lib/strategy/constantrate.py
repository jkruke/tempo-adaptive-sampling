import pandas as pd

from sampler_lib.sampling.models import ServiceOperationQPS
from sampler_lib.strategy.base import AdaptionStrategy


class ConstantRateStrategy(AdaptionStrategy):
    """
    This strategy returns always the same constant sampling rate for each service operation.
    """

    def __init__(self, sampling_rate: float, **common_strategy_args):
        super().__init__(**common_strategy_args)
        self._sampling_rate = sampling_rate

    @property
    def name(self):
        return "constant-rate"

    def compute_probabilities(self, start_time_s: int, end_time_s: int, qps: ServiceOperationQPS) -> pd.DataFrame:
        return super()._invoke_for_each_operation_in_qps(qps=qps, probability_fn=self._get_sampling_rate,
                                                         probability_fn_params={})

    def _get_sampling_rate(self, service: str, operation: str, current_qps: float) -> float:
        return self._sampling_rate
