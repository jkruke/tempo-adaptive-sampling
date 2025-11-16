import logging
import threading
import time


from sampler_lib.config import ServerConfig, LatencyStrategyConfig, DataCollectorConfig, setup_app
from sampler_lib.sampling_server import SamplingServer

ROUND_DURATION = 300 # 5min
running_servers = []


def main():
    for i in range(0, 11):
        weight_avg = round(i / 10, 2)
        weight_variation = round(1 - weight_avg, 2)
        logging.info("=== STARTING SIMULATION WITH weight_avg=%f, weight_variation=%f ===" % (weight_avg, weight_variation))
        start_simulation(strategy_enabled=True, weight_avg=weight_avg, weight_variation=weight_variation, duration=ROUND_DURATION)

        logging.info("Starting temporary sampling server to reset sampling rates to 1.0 for all operations")
        start_simulation(strategy_enabled=False, weight_avg=100, weight_variation=100, duration=30)

        wait_s = 60
        logging.info(f"Waiting {wait_s} seconds ")
        time.sleep(60)


def start_simulation(strategy_enabled: bool, weight_avg: float, weight_variation: float, duration: int):
    thread = threading.Thread(target=run_simulation_in_thread, args=(strategy_enabled, weight_avg, weight_variation), daemon=True)
    thread.start()
    time.sleep(duration)
    for server in running_servers:
        server.stop()
    running_servers.clear()


def run_simulation_in_thread(strategy_enabled: bool, weight_avg: float, weight_variation: float):
    server = SamplingServer(config=ServerConfig(
        grpc_port=5317,
        metrics_port=12345,
        tempo_host="http://localhost:3200",
        initial_sampling_probability=1.0,
        latency_strategy=LatencyStrategyConfig(
            enabled=strategy_enabled,
            weight_avg=weight_avg,
            weight_variation=weight_variation,
        ),
        data_collector=DataCollectorConfig(
            data_file=f"../data/find_params/sampling-data_a{weight_avg}-v{weight_variation}.csv"
        )
    ))
    running_servers.append(server)
    server.serve()


if __name__ == '__main__':
    setup_app()
    main()
