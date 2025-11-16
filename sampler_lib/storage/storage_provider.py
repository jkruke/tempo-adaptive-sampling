import logging

from sampler_lib.config import ServerConfig
from sampler_lib.storage.base import Storage
from sampler_lib.storage.fake import FakeStorage
from sampler_lib.storage.tempo import TempoStorage


class StorageProvider:

    def __init__(self, config: ServerConfig):
        self._config = config
        if self._config.tempo.host:
            self._storage = TempoStorage(tempo_config=self._config.tempo)
        else:
            self.log.warning("No tempo host specified, server will use a fake storage. Sampling rates won't change with this storage!")
            self._storage = FakeStorage()

    @property
    def log(self):
        return logging.getLogger(self.__class__.__name__)

    @property
    def storage(self) -> Storage:
        return self._storage
