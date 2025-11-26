# Tempo Adaptive Sampling

**Adaptive Sampling Server for Grafana Tempo**

This project implements a custom adaptive sampling server for **Grafana Tempo**, enabling dynamic, intelligent sampling decisions for distributed traces to
reduce storage cost while preserving valuable trace data.

---

## Motivation

Grafana Tempo supports **tail-based sampling**, which makes sampling decisions after a trace has finished, enabling more context-aware retention (e.g., only
sample traces with high latency or error status). ([Grafana Labs][1])

However, built-in sampling policies may not meet all use cases, especially in environments with high trace volume or dynamic behavior.
This project provides a **server-side adaptive sampling layer** to make more flexible and automated sampling decisions.

---

## Features

* **Adaptive sampling logic**: Dynamically adjust sampling rates based on trace characteristics or traffic patterns.
* **Supported by OpenTelemetry SDK**: Intended to be used with JaegerRemoteSampler implementations of the OpenTelemetry SDK.
* **Compatibility**: Integrates with Grafana Tempo through its HTTP REST API.

---

## Getting Started

### Prerequisites

* Python 3.13+
* Docker (if running via container)
* Access to a running Grafana Tempo instance (for integration / testing)

### Installation

1. (Recommended) Create a virtual environment:

   ```bash
   python -m venv venv
   source venv/bin/activate
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

### Configuration

Configuration is done via command arguments or environment variables that define how sampling decisions should be made.
See all available configuration options:

```bash
python sampler.py --help
```

### Running the Server

You can run the sampling server locally:

```bash
python sampler.py
```

Or build and run via Docker:

```bash
docker build -t tempo-adaptive-sampler .
docker run tempo-adaptive-sampler
```

---

## Usage

1. Start the sampling server.
2. Configure your OpenTelemetry SDK to use the [JaegerRemoteSampler][2] to poll the sampling rates from the sampling server.
   Recommended configuration with default settings:
   ```
   otel.traces.sampler=jaeger_remote
   otel.traces.sampler.arg=endpoint=http://my-sampling-server:5317,pollingIntervalMs=15000,initialSamplingRate=1.0
   ```
3. Send spans/traces from your applications to Tempo as usual (e.g., via OTLP), for example with this configuration:
   ```
   otel.exporter.otlp.endpoint=http://my-tempo:4317
   otel.exporter.otlp.protocol=grpc
   ```
4. Monitor sampling decisions, tweak policies, and iterate to balance cost vs. observability.

---

[1]: https://grafana.com/docs/tempo/latest/configuration/grafana-agent/tail-based-sampling "Tail-based sampling | Grafana Tempo documentation"
[2]: https://opentelemetry.io/docs/languages/sdk-configuration/general/#otel_traces_sampler "OTEL Traces Sampler | OpenTelemetry SDK"
