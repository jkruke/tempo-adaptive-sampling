from abc import abstractmethod, ABC
from dataclasses import dataclass


@dataclass
class Throughput:
    service: str
    operation: str
    count: int
    # probabilities


@dataclass
class LatencyStats:
    """
    Latency stats with all values in milliseconds.
    """
    service: str
    operation: str
    average: float
    quantile_05: float
    quantile_25: float
    quantile_75: float
    quantile_95: float


# nested map: service -> operation -> throughput.
type ServiceOperationThroughput = dict[str, dict[str, Throughput]]

# ServiceOperationProbabilities contains the sampling probabilities for all operations in a service.
# ie [service][operation] = probability
type ServiceOperationProbabilities = dict[str, dict[str, float]]

# ServiceOperationQPS contains the qps for all operations in a service.
# ie [service][operation] = qps
type ServiceOperationQPS = dict[str, dict[str, float]]

# ServiceOperationLatencies contains the latency stats for all operations in a service.
# ie [service][operation] = LatencyStats
type ServiceOperationLatencies = dict[str, dict[str, LatencyStats]]


@dataclass
class ThroughputBucket:
    throughput: ServiceOperationThroughput
    interval_s: int
    end_time_s: int


class Observer(ABC):
    @abstractmethod
    def update(self):
        pass
