import threading

import uvicorn

from sampler_lib.config import parse_args
from sampler_lib.metrics_api import MetricsAPI
from sampler_lib.sampling_server import SamplingServer
from sampler_lib.storage.storage_provider import StorageProvider

if __name__ == '__main__':
    server_config = parse_args()
    storage_provider = StorageProvider(config=server_config)

    sampling_server = SamplingServer(config=server_config, storage=storage_provider.storage)
    server_thread = threading.Thread(target=sampling_server.serve, daemon=True)
    server_thread.start()

    app = MetricsAPI(storage=storage_provider.storage)
    uvicorn.run(app, host="0.0.0.0", port=server_config.metrics_port)

    sampling_server.stop()
