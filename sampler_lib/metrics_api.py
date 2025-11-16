from fastapi import FastAPI

from sampler_lib.storage.base import Storage


class MetricsAPI(FastAPI):
    def __init__(self, storage: Storage, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.add_api_route("/metrics", self.metrics, methods=["GET"])
        self._storage = storage

    def metrics(self) -> dict:
        return {
            'sampling-rates': self._storage.probabilities,
            'qps': self._storage.qps,
        }
