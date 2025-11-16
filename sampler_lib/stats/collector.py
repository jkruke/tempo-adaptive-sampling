import os
import time

import pandas as pd

from sampler_lib.sampling.models import Observer
from sampler_lib.storage.base import Storage


class AdaptiveDataCollector(Observer):

    def __init__(self, storage: Storage, data_file: str):
        self._storage = storage
        self._data_file = data_file
        self._data = {"timestamp": [], "service": [], "operation": [], "qps": [], "sampling_rate": []}

    def start(self):
        with open(self._data_file, "a") as f:
            f.truncate(0)
        self._storage.register(self)

    def update(self):
        self._save_storage_data()

    def _save_storage_data(self):
        svc_op_prob = self._storage.probabilities
        svc_op_qps = self._storage.qps
        now = time.time()
        for svc, op_prob in svc_op_prob.items():
            for op, prob in op_prob.items():
                self._data["timestamp"].append(now)
                self._data["service"].append(svc)
                self._data["operation"].append(op)
                self._data["sampling_rate"].append(prob)
                self._data["qps"].append(svc_op_qps[svc][op])

        data_df = pd.DataFrame(self._data)
        if os.stat(self._data_file).st_size == 0:
            with_header = True
        else:
            with_header = False
        data_df.to_csv(self._data_file, index=False, header=with_header, mode='a')
