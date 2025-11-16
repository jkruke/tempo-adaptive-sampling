import logging
import threading
from abc import abstractmethod, ABC
from typing import List

import pandas as pd

from sampler_lib.sampling.models import Throughput, ServiceOperationProbabilities, ServiceOperationQPS, Observer


class Storage(ABC):

    def __init__(self):
        self._probabilities: ServiceOperationProbabilities = {}
        self._qps: ServiceOperationQPS = {}
        self._update_listeners: List[Observer] = []
        self._known_services: set[str] = set()
        self._storage_lock = threading.Lock()

    @property
    def log(self):
        return logging.getLogger(self.__class__.__name__)

    @abstractmethod
    def get_all_throughputs(self, start_time_s: int, end_time_s: int) -> list[Throughput]:
        pass

    @abstractmethod
    def get_latency_stats(self, start_time_s: int, end_time_s: int) -> pd.DataFrame:
        pass

    @property
    def probabilities(self) -> ServiceOperationProbabilities:
        return self._probabilities

    def save_probabilities_qps(self, probabilities: ServiceOperationProbabilities, qps: ServiceOperationQPS):
        with self._storage_lock:
            self._probabilities = self._merge_probabilities(self._probabilities, probabilities)
            self._qps = self._merge_qps(self._qps, qps)
            self.log.debug("Updated storage data", extra={"probabilities": self._probabilities, "qps": self._qps})
            self._notify()

    @property
    def qps(self) -> ServiceOperationQPS:
        return self._qps

    def register(self, observer: Observer):
        """
        Registers a new observer for getting notified whenever this storage was updated.
        """
        with self._storage_lock:
            self._update_listeners.append(observer)

    def register_service(self, service_name: str) -> bool:
        """
        Registers a new service that uses adaptive sampling.
        :returns: True if the service was unknown before and now registered, False otherwise.
        """
        if service_name not in self._known_services:
            with self._storage_lock:
                self._known_services.add(service_name)
            self.log.info("A new service was registered for adaptive sampling.", extra={"serviceName": service_name})
            return True
        return False

    def _notify(self):
        for listener in self._update_listeners:
            listener.update()

    @staticmethod
    def _merge_probabilities(prob_a: ServiceOperationProbabilities, prob_b: ServiceOperationProbabilities) -> ServiceOperationProbabilities:
        merged = prob_a.copy()
        for service, operations_b in prob_b.items():
            if service in merged:
                # Service exists in both, merge the inner dictionaries
                merged[service].update(operations_b)
            else:
                # Service only exists in b, add it to the merged dictionary
                merged[service] = operations_b.copy()
        return merged

    @staticmethod
    def _merge_qps(qps_before: ServiceOperationQPS, qps_after: ServiceOperationQPS) -> ServiceOperationQPS:
        qps_new = qps_after.copy()

        for service, ops_before in qps_before.items():
            if service not in qps_new:
                # the service was unknown in qps_after, so add all operations with 0.0 QPS
                qps_new[service] = dict.fromkeys(ops_before, 0.0)
            else:
                for op, val_before in ops_before.items():
                    if op not in qps_new[service]:
                        # set QPS to 0.0 because it is unseen in qps_after
                        qps_new[service][op] = 0.0
        return qps_new
