import argparse
import logging
import os
from dataclasses import dataclass

import pandas as pd
from logfmter import Logfmter


@dataclass
class LatencyStrategyConfig:
    enabled: bool
    weight_avg: float
    weight_variation: float


@dataclass
class FrequencyStrategyConfig:
    enabled: bool
    target_samples_per_second: float
    delta_tolerance: float


@dataclass
class DataCollectorConfig:
    data_file: str


@dataclass
class TempoConfig:
    host: str
    username: str
    password: str


@dataclass
class ServerConfig:
    grpc_port: int
    metrics_port: int
    initial_sampling_probability: float
    min_sampling_probability: float
    tempo: TempoConfig
    latency_strategy: LatencyStrategyConfig
    frequency_strategy: FrequencyStrategyConfig
    data_collector: DataCollectorConfig


class EnvDefault(argparse.Action):
    """
    This class is taken from https://stackoverflow.com/a/10551190
    """

    def __init__(self, envvar, required=True, default=None, **kwargs):
        if envvar:
            if envvar in os.environ:
                default = os.environ[envvar]
        if required and default:
            required = False
        super(EnvDefault, self).__init__(default=default, required=required,
                                         **kwargs)

    def __call__(self, parser, namespace, values, option_string=None):
        setattr(namespace, self.dest, values)


def str_to_bool(s):
    """Converts a string to a boolean value."""
    s = s.lower()
    if s in ('true', '1'):
        return True
    elif s in ('false', '0'):
        return False
    else:
        raise argparse.ArgumentTypeError('Boolean value expected.')


def parse_args() -> ServerConfig:
    parser = argparse.ArgumentParser()
    parser.add_argument("--grpc-port", action=EnvDefault, envvar='GRPC_PORT',
                        type=int, default=5317, help="Serving gRPC port for remote sampling clients.")
    parser.add_argument("--metrics-port", action=EnvDefault, envvar='METRICS_PORT',
                        type=int, default=12345, help="Port for accessing the HTTP metrics API of this server.")
    parser.add_argument("--tempo-host", action=EnvDefault, envvar='TEMPO_HOST',
                        type=str, default="http://localhost:3200", help="Host of the tempo query instance.")
    parser.add_argument("--tempo-username", action=EnvDefault, envvar='TEMPO_USERNAME',
                        type=str, default="", required=False, help="Username of the tempo query instance. May be empty.")
    parser.add_argument("--tempo-password", action=EnvDefault, envvar='TEMPO_PASSWORD',
                        type=str, default="", required=False, help="Password of the tempo query instance. May be empty.")
    parser.add_argument("--initial-sampling-probability", action=EnvDefault, envvar='INITIAL_SAMPLING_PROBABILITY',
                        type=str, default=1.0, help="The initial sampling probability for all new operations.")
    parser.add_argument("--min-sampling-probability", action=EnvDefault, envvar='MIN_SAMPLING_PROBABILITY',
                        type=float, default=1e-5, help="The minimum sampling probability for each service operation. Default: 1 in 100k.")

    parser.add_argument("--latency-strategy-enabled", action=EnvDefault, envvar='LATENCY_STRATEGY_ENABLED',
                        type=str_to_bool, default=False, required=False, help="Enables the latency-based adaption strategy.")
    parser.add_argument("--latency-weight-avg", action=EnvDefault, envvar='LATENCY_WEIGHT_AVG',
                        type=float, default=0.8, help="Weight for average latency.")
    parser.add_argument("--latency-weight-variation", action=EnvDefault, envvar='LATENCY_WEIGHT_VARIATION',
                        type=float, default=0.2, help="Weight for latency variation.")

    parser.add_argument("--frequency-strategy-enabled", action=EnvDefault, envvar='FREQUENCY_STRATEGY_ENABLED',
                        type=str_to_bool, default=False, required=False, help="Enables the frequency-based adaption strategy.")
    parser.add_argument("--frequency-target-samples-per-second", action=EnvDefault, envvar='FREQUENCY_TARGET_SAMPLES_PER_SECOND',
                        type=float, default=1.0, help="Target samples per seconds for each service operation.")
    parser.add_argument("--frequency-delta-tolerance", action=EnvDefault, envvar='FREQUENCY_DELTA_TOLERANCE',
                        type=float, default=0.3, help="Tolerance of actual samples per second relative to target samples per second. Default: 30%%.")

    parser.add_argument("--collector-data-file", action=EnvDefault, envvar='COLLECTOR_DATA_FILE',
                        type=str, default="data/sampling-data.csv", help="File path for storing statistic data.")
    args = parser.parse_args()
    return ServerConfig(
        grpc_port=args.grpc_port,
        metrics_port=args.metrics_port,
        initial_sampling_probability=args.initial_sampling_probability,
        min_sampling_probability=args.min_sampling_probability,
        tempo=TempoConfig(
            host=args.tempo_host,
            username=args.tempo_username,
            password=args.tempo_password,
        ),
        latency_strategy=LatencyStrategyConfig(
            enabled=args.latency_strategy_enabled,
            weight_avg=args.latency_weight_avg,
            weight_variation=args.latency_weight_variation,
        ),
        frequency_strategy=FrequencyStrategyConfig(
            enabled=args.frequency_strategy_enabled,
            target_samples_per_second=args.frequency_target_samples_per_second,
            delta_tolerance=args.frequency_delta_tolerance,
        ),
        data_collector=DataCollectorConfig(
            data_file=args.collector_data_file,
        ),
    )


def setup_app():
    pd.set_option('display.max_columns', None)
    pd.set_option('display.max_colwidth', None)
    pd.set_option('display.width', 1000)

    handler = logging.StreamHandler()
    handler.setFormatter(Logfmter(keys=['timestamp', 'level', 'name'],
                                  mapping={'timestamp': 'asctime', 'level': 'levelname'}))

    logging.basicConfig(handlers=[handler], level=logging.DEBUG)
    logging.getLogger("urllib3.connectionpool").setLevel(logging.INFO)
