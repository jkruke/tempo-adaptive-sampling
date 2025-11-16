import logging
from concurrent import futures

import grpc

import jaeger_idl_proto.sampling_pb2_grpc as jp_grpc
from sampler_lib.config import ServerConfig, setup_app
from sampler_lib.sampling.aggregator import Aggregator
from sampler_lib.sampling.provider import AdaptiveSamplingProvider
from sampler_lib.stats.collector import AdaptiveDataCollector
from sampler_lib.storage.base import Storage
from sampler_lib.strategy.constantrate import ConstantRateStrategy
from sampler_lib.strategy.frequency import FrequencyBasedStrategy
from sampler_lib.strategy.latency import LatencyBasedStrategy


class SamplingServer:

    def __init__(self, config: ServerConfig, storage: Storage):
        self._config = config
        self._storage = storage
        self._grpc_server = None

    @property
    def log(self):
        return logging.getLogger(self.__class__.__name__)

    def serve(self):
        setup_app()
        self.log.info("Initializing sampling server")
        self._grpc_server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))

        common_strategy_args = {
            'storage': self._storage,
            'min_sampling_probability': self._config.min_sampling_probability,
            'initial_sampling_probability': self._config.initial_sampling_probability,
        }

        strategies = []
        if self._config.latency_strategy.enabled:
            latency_based_strategy = LatencyBasedStrategy(weight_avg=self._config.latency_strategy.weight_avg,
                                                          weight_variation=self._config.latency_strategy.weight_variation,
                                                          **common_strategy_args)
            strategies.append(latency_based_strategy)
        if self._config.frequency_strategy.enabled:
            frequency_based_strategy = FrequencyBasedStrategy(target_samples_per_second=self._config.frequency_strategy.target_samples_per_second,
                                                              delta_tolerance=self._config.frequency_strategy.delta_tolerance,
                                                              **common_strategy_args,
                                                              )
            strategies.append(frequency_based_strategy)

        if len(strategies) == 0:
            self.log.warning("No strategies configured. Falling back to a strategy that always calculates sampling rates of 1.0 (100%)")
            strategies.append(ConstantRateStrategy(sampling_rate=1.0, **common_strategy_args))

        aggregator = Aggregator(self._storage,
                                calculation_delay_s=20,
                                aggregation_window_s=10,
                                aggregation_interval_s=30,  # set to (calculation_delay + aggregation_window) to wait until new sampling rates have taken effect
                                aggregation_buckets=1,
                                adaption_strategies=strategies)
        aggregator.start()

        sampling_provider = AdaptiveSamplingProvider(self._storage,
                                                     default_sampling_probability=self._config.initial_sampling_probability)
        sampling_provider.start()

        AdaptiveDataCollector(self._storage, data_file=self._config.data_collector.data_file).start()

        jp_grpc.add_SamplingManagerServicer_to_server(sampling_provider, self._grpc_server)
        port = self._config.grpc_port
        self._grpc_server.add_insecure_port(f"[::]:{port}")
        self._grpc_server.start()
        self.log.info(f"Sampling server started. Listening on port {port}")
        try:
            self._grpc_server.wait_for_termination()
        except KeyboardInterrupt:
            self.log.info("Server shutting down")
        self.log.info("Server was shut down")

    def stop(self):
        self._grpc_server.stop(grace=1)
