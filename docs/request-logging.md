# Request Logging

`lauren_logging` ships a `request_logging()` factory that produces a Lauren middleware logging every HTTP request.

## Usage

```python
from lauren import LaurenFactory, module, use_middlewares
from lauren_logging import LoggingModule, LoggingConfig
from lauren_logging.middleware import request_logging

@module(
    imports=[LoggingModule.for_root(LoggingConfig.for_development())],
    controllers=[...],
)
class AppModule:
    pass

app = LaurenFactory.create(AppModule, global_middlewares=[request_logging()])
```

## Options

```python
request_logging(
    level=LogLevel.INFO,          # log level for successful requests
    error_level=LogLevel.ERROR,   # log level for 5xx responses
    include_headers=False,        # whether to log request headers
    exclude_paths=["/health"],    # paths to skip
)
```
