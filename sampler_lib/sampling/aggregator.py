import logging
import threading
import time
from collections import deque
from typing import List

import numpy as np
import pandas as pd

from sampler_lib.sampling.models import ServiceOperationThroughput, Throughput, ThroughputBucket, ServiceOperationQPS, ServiceOperationProbabilities
from sampler_lib.sampling.weight_vector_cache import WeightVectorCache
from sampler_lib.storage.base import Storage
from sampler_lib.strategy.base import AdaptionStrategy


class Aggregator:

    def __init__(self,
                 storage: Storage,
                 aggregation_interval_s: int,
                 aggregation_window_s: int,
                 calculation_delay_s: int,
                 aggregation_buckets: int,
                 adaption_strategies: List[AdaptionStrategy]):
        """
        The Aggregator is responsible for frequently updating sampling probabilities by polling the trace backend and performing calculations
        for adapting the sampling rates, using the provided adaption strategies.

        :param storage: The instance of the trace storage to use, known as a trace backend.
        :param aggregation_interval_s: The interval to query for traces and update sampling rates.
        :param aggregation_window_s The period for which traces should be inspected.
        :param calculation_delay_s: Delay/Offset in seconds for querying traces. Ensures that all traces has been arrived at the backend.
        :param aggregation_buckets: The amount of previous aggregation buckets that should influence the sampling rate. Older buckets make less influence.
        :param adaption_strategies: A list of adaption strategies to use.
        """
        self._storage = storage
        self._aggregation_interval_s = aggregation_interval_s
        self._aggregation_window_s = aggregation_window_s
        self._calculation_delay_s = calculation_delay_s
        self._strategies = adaption_strategies
        if len(adaption_strategies) == 0:
            raise ValueError('No adaption strategies defined.')

        self._weight_vector_cache = WeightVectorCache()
        self._throughput_buckets: deque[ThroughputBucket] = deque(maxlen=aggregation_buckets)

    @property
    def log(self):
        return logging.getLogger(self.__class__.__name__)

    def start(self):
        threading.Thread(target=self._run_aggregation_loop, daemon=True).start()
        self.log.info('Aggregator started with adaption strategies: {}'.format([s.name for s in self._strategies]))

    def _run_aggregation_loop(self):
        self.log.info(f"Starting aggregation loop that aggregates throughput every {self._aggregation_interval_s} seconds")
        while True:
            self._run_calculation()
            self.log.info("Aggregated trace throughput and updated sampling rates", extra={"throughputBuckets": len(self._throughput_buckets)})
            time.sleep(self._aggregation_interval_s)

    def _run_calculation(self):
        now = time.time()
        start_time_s = int(now - self._aggregation_window_s - self._calculation_delay_s)
        end_time_s = int(now - self._calculation_delay_s)
        all_throughputs = self._storage.get_all_throughputs(start_time_s, end_time_s)
        if len(all_throughputs) == 0:
            # don't update sampling rates when there is no new throughput
            return
        aggregated_throughputs = self._aggregate_throughputs(all_throughputs)
        self._throughput_buckets.appendleft(ThroughputBucket(
            throughput=aggregated_throughputs,
            interval_s=end_time_s - start_time_s,
            end_time_s=end_time_s,
        ))
        qps = self._compute_qps()
        probabilities_dfs = [s.compute_probabilities(start_time_s, end_time_s, qps) for s in self._strategies]
        combined_df = pd.concat(probabilities_dfs, ignore_index=True)
        merged_df = (combined_df.groupby(by=['service', 'operation']).agg(probability=("probability", lambda p: np.average(p)))
                     .reset_index())
        probabilities = self._dataframe_to_dict(merged_df)
        self._storage.save_probabilities_qps(probabilities, qps)

    @staticmethod
    def _aggregate_throughputs(throughputs: list[Throughput]) -> ServiceOperationThroughput:
        aggregated_throughputs = {}
        for throughput in throughputs:
            service = throughput.service
            operation = throughput.operation
            if service not in aggregated_throughputs:
                aggregated_throughputs[service]: dict[str, Throughput] = {}
            if operation in aggregated_throughputs[service]:
                # aggregate throughputs for the same service-operation pair
                t: Throughput = aggregated_throughputs[service][operation]
                t.count += throughput.count
            else:
                aggregated_throughputs[service][operation] = Throughput(
                    service=service,
                    operation=operation,
                    count=throughput.count,
                )
        return aggregated_throughputs

    def _compute_qps(self) -> ServiceOperationQPS:
        ret_qps = {}
        svc_op_qps = self._throughput_to_qps()
        for svc, op_qps in svc_op_qps.items():
            if svc not in ret_qps:
                ret_qps[svc] = {}
            for op, qps in op_qps.items():
                avg_qps = self.calculate_weighted_qps(qps)
                ret_qps[svc][op] = avg_qps
        return ret_qps

    def _throughput_to_qps(self) -> ServiceOperationQPS:
        qps = {}
        for bucket in self._throughput_buckets:
            for svc, ops in bucket.throughput.items():
                if svc not in qps:
                    qps[svc] = {}
                for op, throughput in ops.items():
                    values = qps[svc].get(op, [])
                    values.append(self.calculate_qps(throughput.count, bucket.interval_s))
                    qps[svc][op] = values
        return qps

    @staticmethod
    def calculate_qps(count: int, interval_s: int) -> float:
        return count / float(interval_s)

    def calculate_weighted_qps(self, all_qps: list[float]) -> float:
        if len(all_qps) == 0:
            return 0
        weights = self._weight_vector_cache.get_weights(len(all_qps))
        weighted_qps = np.array(all_qps) * weights
        return np.sum(weighted_qps).astype(float)

    @staticmethod
    def _dataframe_to_dict(merged_df: pd.DataFrame) -> ServiceOperationProbabilities:
        grouped = merged_df.groupby('service')

        return {
            service: {
                op_df['operation']: op_df['probability']
                for _, op_df in operations_df.iterrows()
            }
            for service, operations_df in grouped
        }
