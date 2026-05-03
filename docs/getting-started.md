# Getting Started

## Installation

```bash
uv add lauren-logging
```

## Basic Usage

Register `LoggingModule` in your root module using one of the preset configs:

```python
from lauren import LaurenFactory, module
from lauren_logging import LoggingModule, LoggingConfig

# Development — coloured console output at DEBUG
@module(
    imports=[LoggingModule.for_root(LoggingConfig.for_development())],
    controllers=[...],
)
class AppModule:
    pass

app = LaurenFactory.create(AppModule)
```

## Config Presets

### Development

```python
cfg = LoggingConfig.for_development(level=LogLevel.DEBUG)
```

Uses `ConsoleBackend` with colour auto-detection.

### Production

```python
from lauren_logging.backends import StructlogBackend

backend = StructlogBackend()
cfg = LoggingConfig.for_production(backend, level=LogLevel.INFO)
```

### Testing

```python
config, backend = LoggingConfig.for_testing()
# backend.records — list of captured LogRecord objects
```

## Injecting the Logger

```python
from lauren import injectable
from lauren.types import Scope
from lauren_logging import LoggingService

@injectable(scope=Scope.SINGLETON)
class MyService:
    def __init__(self, logger: LoggingService) -> None:
        self._log = logger.bind(context="MyService")

    async def do_work(self) -> None:
        self._log.info("Working...")
```
