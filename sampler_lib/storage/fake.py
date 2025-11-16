from sampler_lib.sampling.models import Throughput, LatencyStats
from sampler_lib.storage.base import Storage


class FakeStorage(Storage):
    """
    Used for development and testing
    """

    def get_all_throughputs(self, start_time_s: int, end_time_s: int) -> list[Throughput]:
        return [
            Throughput(service='service-1', operation='operation-1', count=1),
            Throughput(service='service-1', operation='operation-2', count=10),
            Throughput(service='service-1', operation='operation-3', count=100),
            Throughput(service='service-1', operation='operation-4', count=1000),
        ]

    def get_latency_stats(self, start_time_s: int, end_time_s: int) -> list[LatencyStats]:
        return [
            LatencyStats(service='service-1', operation='operation-1', average=100, quantile_05=50, quantile_25=75, quantile_75=125, quantile_95=150),
            LatencyStats(service='service-1', operation='operation-2', average=50, quantile_05=40, quantile_25=45, quantile_75=55, quantile_95=60),
        ]
