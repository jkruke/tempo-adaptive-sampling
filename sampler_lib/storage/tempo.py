import logging
from datetime import datetime

import pandas as pd
import requests
from requests.auth import HTTPBasicAuth

from sampler_lib.config import TempoConfig
from sampler_lib.sampling.models import Throughput, LatencyStats
from sampler_lib.storage.base import Storage


class TempoClient:
    def __init__(self, hostname: str, username: str, password: str):
        self._host = hostname
        if username and password:
            self._auth = HTTPBasicAuth(username, password)
            self.log.info("Using basic auth username and password", extra={"username": username})
        else:
            self._auth = None

    @property
    def log(self):
        return logging.getLogger(self.__class__.__name__)

    def metrics_query(self, query, start_time, end_time):
        url = f"{self._host}/api/metrics/query"
        params = {
            "q": query,
            "start": start_time,
            "end": end_time,
            "step": f"{end_time - start_time}s",
        }
        try:
            response = requests.get(url, params=params, auth=self._auth)
        except requests.exceptions.ConnectionError:
            self.log.critical("Cannot connect to tempo service. Application will not work properly!")
            return {}
        response.raise_for_status()
        return response.json()


class TempoStorage(Storage):

    def __init__(self, tempo_config: TempoConfig):
        super().__init__()
        self._tempo_client = TempoClient(hostname=tempo_config.host, username=tempo_config.username, password=tempo_config.password)
        self._update_queries()

    @property
    def log(self):
        return logging.getLogger(self.__class__.__name__)

    def register_service(self, service_name: str):
        if super().register_service(service_name):
            self._update_queries()

    def get_all_throughputs(self, start_time_s: int, end_time_s: int) -> list[Throughput]:
        if len(self._known_services) == 0:
            self.log.info("No services registered. Throughputs will be empty.")
            return []
        response_json = self._tempo_client.metrics_query(query=self._query_trace_counts, start_time=start_time_s, end_time=end_time_s)
        series = self._get_series_from_response(response_json)
        if series.empty:
            self.log.warning("No trace metrics found. Throughput is empty", extra={
                'startTime': datetime.fromtimestamp(start_time_s), 'endTime': datetime.fromtimestamp(end_time_s), 'interval': end_time_s - start_time_s,
                'query': self._query_trace_counts
            })
            return []
        print(series.head(10))
        throughputs = []
        for _, row in series.iterrows():
            throughputs.append(Throughput(service=row['service'],
                                          operation=row['operation'],
                                          count=row['value']))
        self.log.debug(f"Found {len(throughputs)} throughput entries",
                       extra={'startTime': datetime.fromtimestamp(start_time_s),
                              'endTime': datetime.fromtimestamp(end_time_s),
                              'interval': end_time_s - start_time_s})
        return throughputs

    def get_latency_stats(self, start_time_s: int, end_time_s: int) -> pd.DataFrame:
        if len(self._known_services) == 0:
            self.log.info("No services registered. Latency stats will be empty empty.")
            return pd.DataFrame()
        kwargs = {"start_time_s": start_time_s, "end_time_s": end_time_s}
        avg_duration_df = self._get_average_durations(**kwargs)
        quantile_05_df = self._get_quantiles(0.05, **kwargs)
        quantile_25_df = self._get_quantiles(0.25, **kwargs)
        quantile_75_df = self._get_quantiles(0.75, **kwargs)
        quantile_95_df = self._get_quantiles(0.95, **kwargs)

        quantiles_df = pd.merge(quantile_05_df, quantile_25_df, on=['service', 'operation'], how='left', validate='one_to_one')
        quantiles_df = pd.merge(quantiles_df, quantile_75_df, on=['service', 'operation'], how='left', validate='one_to_one')
        quantiles_df = pd.merge(quantiles_df, quantile_95_df, on=['service', 'operation'], how='left', validate='one_to_one')
        stats_df = pd.merge(quantiles_df, avg_duration_df, on=['service', 'operation'], how='left', validate='one_to_one')
        print(stats_df.head(10))
        latency_stats = []  #
        for _, row in stats_df.iterrows():
            latency_stats.append(LatencyStats(service=row['service'],
                                              operation=row['operation'],
                                              average=row['avg'],
                                              quantile_05=row['q(0.05)'],
                                              quantile_25=row['q(0.25)'],
                                              quantile_75=row['q(0.75)'],
                                              quantile_95=row['q(0.95)']))
        self.log.debug(f"Found {len(stats_df)} latency stats entries",
                       extra={'startTime': datetime.fromtimestamp(start_time_s),
                              'endTime': datetime.fromtimestamp(end_time_s),
                              'interval': end_time_s - start_time_s})
        return stats_df

    def _get_average_durations(self, start_time_s: int, end_time_s: int) -> pd.DataFrame:
        avg_duration_df = self._get_series_from_response(
            self._tempo_client.metrics_query(query=self._query_avg_duration, start_time=start_time_s, end_time=end_time_s))
        avg_duration_df['avg'] = avg_duration_df['value'] / 1e6  # convert nanoseconds to milliseconds
        avg_duration_df = avg_duration_df.drop(columns=['value'])
        return avg_duration_df

    def _get_quantiles(self, quantile: float, start_time_s: int, end_time_s: int) -> pd.DataFrame:
        quantiles_df = self._get_series_from_response(
            self._tempo_client.metrics_query(query=self._query_quantile_tpl % quantile, start_time=start_time_s, end_time=end_time_s))
        quantiles_df[f"q({quantile})"] = quantiles_df['value'] * 1000  # convert seconds to milliseconds
        quantiles_df = quantiles_df.drop(columns=['value', 'p'])
        return quantiles_df

    @staticmethod
    def _get_series_from_response(response_json) -> pd.DataFrame:
        if 'series' not in response_json:
            return pd.DataFrame()
        series = response_json['series']
        series_df = pd.DataFrame(series)
        labels_df = series_df.apply(TempoStorage._extract_labels, axis=1)
        labels_df = labels_df.rename(columns={
            'resource.k8s.namespace.name': 'namespace',
            'rootServiceName': 'service',
            'name': 'operation',
        })
        series_labeled = (pd.concat([series_df, labels_df], axis=1)
                          .drop(columns=['labels', 'promLabels']))
        # TODO remove this when multi-namespaces are supported:
        if 'namespace' in series_labeled.columns:
            series_labeled = series_labeled[series_labeled['namespace'] == 'sophora-latest']
            series_labeled = series_labeled.drop(columns=['namespace'])

        return series_labeled

    @staticmethod
    def _extract_labels(row):
        new_cols = {}
        for label in row['labels']:
            key = label['key']
            value = list(label['value'].values())[0]
            new_cols[key] = value
        return pd.Series(new_cols)

    def _update_queries(self) -> None:
        by = "by (resource.k8s.namespace.name, trace:rootService, span:name)"

        svc_conditions = " || ".join(['rootServiceName="%s"' % service for service in self._known_services])
        base = "span:name=trace:rootName"
        if svc_conditions:
            base = base + f" && ({svc_conditions})"
        base = "{%s}" % base

        self._query_trace_counts = base + " | count_over_time() " + by
        self._query_avg_duration = base + " | avg_over_time(trace:duration) " + by
        self._query_quantile_tpl = base + " | quantile_over_time(trace:duration, %s) " + by

        self.log.debug(f"Updated query for trace counts: {self._query_trace_counts}")
        self.log.debug(f"Updated query for avg duration: {self._query_avg_duration}")
        self.log.debug(f"Updated query template for quantile: {self._query_quantile_tpl}")
