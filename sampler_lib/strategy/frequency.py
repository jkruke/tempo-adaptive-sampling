import logging
import math

import pandas as pd

from sampler_lib.sampling.models import ServiceOperationQPS
from sampler_lib.strategy.base import AdaptionStrategy


class FrequencyBasedStrategy(AdaptionStrategy):
    """
    This strategy adapts sampling rates to achieve the targeted maximum samples per seconds for each service operation.
    """

    def __init__(self,
                 target_samples_per_second: float,
                 delta_tolerance: float,
                 **kwargs,
                 ):
        """
        :param target_samples_per_second: The target sampling rate for all operations. If `None`, TPS-based adaption is disabled.
        :param delta_tolerance The acceptable amount of deviation between the observed and the desired (target) throughput for an operation, expressed as a ratio.
        :param kwargs: See params of the base class.
        """
        super().__init__(**kwargs)
        self._target_samples_per_second = target_samples_per_second
        self._delta_tolerance = delta_tolerance

        self._probability_calculator = PercentageChangeCappedCalculator()

    @property
    def name(self):
        return 'frequency-based'

    @property
    def log(self):
        return logging.getLogger(self.__class__.__name__)

    def compute_probabilities(self, start_time_s: int, end_time_s: int, qps: ServiceOperationQPS) -> pd.DataFrame:
        return super()._invoke_for_each_operation_in_qps(qps=qps, probability_fn=self._compute_frequency_based_probability,
                                                         probability_fn_params={})

    def _compute_frequency_based_probability(self, service: str, operation: str, current_qps: float) -> float:
        probabilities = self._storage.probabilities
        if service in probabilities and operation in probabilities[service]:
            old_probability = probabilities[service][operation]
        else:
            old_probability = self._initial_sampling_probability

        if self._within_tolerance(current_qps, self._target_samples_per_second):
            # qps is close enough to target qps
            return old_probability

        if math.isclose(current_qps, 0, abs_tol=0):
            # Edge case; we double the sampling probability if the QPS is 0 so that we force the service
            new_probability = old_probability * 2.0
            self.log.warning("Doubled sampling probability because qps=0",
                             extra={"service": service, "operation": operation, "newProbability": new_probability, "oldProbability": old_probability})
        else:
            new_probability = self._probability_calculator.calculate(self._target_samples_per_second, current_qps, old_probability)

        return min(1.0, max(self._min_sampling_probability, new_probability))

    def _within_tolerance(self, actual: float, expected: float) -> bool:
        return abs(actual - expected) / expected < self._delta_tolerance


class PercentageChangeCappedCalculator:
    """
        This is a probability calculator that caps the probability
        change to a certain percentage of the previous probability.
        Given prevProb = 0.1, newProb = 0.5, and increase_cap = 0.5:
        (0.5 - 0.1)/0.1 = 400% increase. Given that our increase_cap is 50%, the probability can only
        increase to 0.15.
        Given prevProb = 0.4, newProb = 0.5, and increase_cap = 0.5:
        (0.5 - 0.4)/0.4 = 25% increase. Given that this is below our cap of 50%, the probability
        can increase to 0.5.
        The same concept applies for percentage decrease using the defined decrease_cap.
    """

    def __init__(self):
        self._percentage_increase_cap = 1.0  # cap the maximum probability increase by 100%
        self._percentage_decrease_cap = 1.0  # cap the maximum probability decrease by 100%

    def calculate(self, target_qps: float, current_qps: float, prev_probability: float) -> float:
        factor = target_qps / current_qps
        new_probability = prev_probability * factor
        percent_change = (new_probability - prev_probability) / prev_probability
        if percent_change > self._percentage_increase_cap:
            new_probability = prev_probability + (prev_probability * self._percentage_increase_cap)
        if percent_change < -self._percentage_decrease_cap:
            new_probability = prev_probability - (prev_probability * self._percentage_decrease_cap)
        return new_probability
