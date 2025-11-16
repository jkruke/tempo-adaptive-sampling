import logging

import numpy as np
import pandas as pd

from sampler_lib.sampling.models import ServiceOperationQPS
from sampler_lib.strategy.base import AdaptionStrategy


class LatencyBasedStrategy(AdaptionStrategy):
    """
        Calculates sampling rates for each operation based on a weighted multiplicative approach.
        Normalization is performed per service.
    """

    def __init__(self, weight_avg=1, weight_variation=1, **kwargs):
        """
        :param weight_avg: Weight (exponent) for average latency.
        :param weight_variation: Weight (exponent) for the variation of the latency.
        :param kwargs: See params of the base class.
        """
        super().__init__(**kwargs)
        self._weight_avg = weight_avg
        self._weight_variation = weight_variation
        self.log.info("Initialized latency based strategy.", extra={"weightAvg": weight_avg, "weightVariation": weight_variation})

    @property
    def name(self):
        return 'latency-based'

    @property
    def log(self):
        return logging.getLogger(self.__class__.__name__)

    def compute_probabilities(self, start_time_s: int, end_time_s: int, qps: ServiceOperationQPS) -> pd.DataFrame:
        df = self._storage.get_latency_stats(start_time_s=start_time_s, end_time_s=end_time_s)

        df['iqr'] = df['q(0.75)'] - df['q(0.25)']
        df['coefficient_of_variation'] = np.where(df['avg'] != 0, df['iqr'] / df['avg'], 0)
        df['max_variation_per_service'] = df.groupby('service')['coefficient_of_variation'].transform('max')

        df['var_normalized'] = df['coefficient_of_variation'] / df['max_variation_per_service']
        df['avg_normalized'] = df['avg'].apply(self._sigma_d)

        df['sampling_rate'] = (df['var_normalized'] * self._weight_variation + df['avg_normalized'] * self._weight_avg) / (
                self._weight_variation + self._weight_avg)

        sampling_rates_df = df[['operation', 'service', 'sampling_rate']]
        print(sampling_rates_df.head(10))
        return super()._invoke_for_each_operation_in_qps(qps=qps, probability_fn=self._get_probability,
                                                         probability_fn_params={"sampling_rates_df": sampling_rates_df})

    @staticmethod
    def _sigma_d(avg_duration):
        return 1 / (1 + np.exp(-0.08 * (avg_duration - 20)))

    def _get_probability(self, service: str, operation: str, current_qps: float, sampling_rates_df: pd.DataFrame) -> float:
        row = sampling_rates_df[(sampling_rates_df['service'] == service) & (sampling_rates_df['operation'] == operation)]['sampling_rate']
        if not row.empty:
            probability = row.values[0]
        else:
            probability = self._initial_sampling_probability
        return min(1.0, max(self._min_sampling_probability, probability))
