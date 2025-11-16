import logging
import threading

import jaeger_idl_proto.sampling_pb2 as jp
import jaeger_idl_proto.sampling_pb2_grpc as jp_grpc
from sampler_lib.sampling.models import Observer
from sampler_lib.storage.base import Storage


class AdaptiveSamplingProvider(jp_grpc.SamplingManagerServicer, Observer):

    def __init__(self, storage: Storage, default_sampling_probability: float):
        self._default_sampling_probability = default_sampling_probability
        self._strategy_responses = {}
        self._default_response = self._generate_default_sampling_strategy_response()
        self._strategy_lock = threading.Lock()
        self._storage = storage

    @property
    def log(self):
        return logging.getLogger(self.__class__.__name__)

    def update(self):
        self._update_strategies()

    def GetSamplingStrategy(self, request, context):
        service_name = request.serviceName

        with self._strategy_lock:
            if service_name in self._strategy_responses:
                response = self._strategy_responses[service_name]
            else:
                response = self._default_response
                self._storage.register_service(service_name)
        # self.log.debug(f"Sampling Strategy Response: {response}", extra={"serviceName": service_name})
        return response

    def start(self):
        self._update_strategies()
        self._storage.register(self)

    def _update_strategies(self):
        with self._strategy_lock:
            self._strategy_responses = {}
            total_operations = 0
            for svc, op_probabilities in self._storage.probabilities.items():
                op_strategies = []
                for op, probability in op_probabilities.items():
                    op_strategies.append(jp.OperationSamplingStrategy(
                        operation=op,
                        probabilisticSampling=jp.ProbabilisticSamplingStrategy(
                            samplingRate=probability,
                        )
                    ))
                    total_operations += 1
                strategy = self._generate_default_sampling_strategy_response(per_operation_strategies=op_strategies)
                self._strategy_responses[svc] = strategy
        self.log.info("Updated strategy responses", extra={'strategies': len(self._strategy_responses),
                                                           'totalOperations': total_operations})

    def _generate_default_sampling_strategy_response(self, per_operation_strategies=[]):
        default_strategies = jp.PerOperationSamplingStrategies(
            defaultSamplingProbability=self._default_sampling_probability,
            defaultLowerBoundTracesPerSecond=1.0,  # this parameter is not used by OTEL's JaegerRemoteSampler
            perOperationStrategies=per_operation_strategies,
        )
        response = jp.SamplingStrategyResponse(
            strategyType=jp.PROBABILISTIC,
            probabilisticSampling=jp.ProbabilisticSamplingStrategy(samplingRate=self._default_sampling_probability),
            operationSampling=default_strategies,
        )
        return response
