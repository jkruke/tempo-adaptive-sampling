import logging

import grpc

from jaeger_idl_proto.sampling_pb2 import SamplingStrategyParameters
from jaeger_idl_proto.sampling_pb2_grpc import SamplingManagerStub
from sampler_lib import config

SERVER_PORT = 5317


def get_sampling_strategy(stub: SamplingManagerStub):
    service_name = "my-service"
    request = SamplingStrategyParameters(serviceName=service_name)
    try:
        logging.debug("Requesting sampling strategy", extra={"serviceName": service_name})
        response = stub.GetSamplingStrategy(request)
        logging.debug("Received response!")
        logging.info(response)
    except grpc.RpcError as e:
        logging.error("An error occurred: %s", e)


def run():
    with grpc.insecure_channel(f"localhost:{SERVER_PORT}") as channel:
        stub = SamplingManagerStub(channel)
        get_sampling_strategy(stub)


if __name__ == "__main__":
    config.setup_app()
    run()
