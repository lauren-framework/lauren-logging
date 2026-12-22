# Getting started

Every Python block on this page runs as written, in order. Install the package as shown
on the [home page](index.md#installation).

## Choose a configuration

`LoggingConfig` has three presets:

```python
from lauren_logging import ConsoleBackend, LoggingConfig, QueueBackend

# ConsoleBackend at DEBUG, coloured on a terminal.
development = LoggingConfig.for_development()

# Your backend at INFO, with ContextvarsProcessor() and RedactSecrets().
production = LoggingConfig.for_production(QueueBackend(ConsoleBackend()))

# (config, InMemoryBackend) at DEBUG; errors inside logging are raised.
testing, captured = LoggingConfig.for_testing()
```

Or spell it out:

```python
from lauren_logging import ContextvarsProcessor, RedactSecrets, StdlibBackend

config = LoggingConfig(
    backend=StdlibBackend(format="json"),
    level="INFO",
    processors=[ContextvarsProcessor(), RedactSecrets()],
    global_tags={"service": "billing", "env": "production"},
)
```

## Inject the logger

```python
from lauren import LaurenFactory, injectable, module
from lauren_logging import LoggingModule, LoggingService


@injectable()
class BillingService:
    def __init__(self, log: LoggingService) -> None:
        self.log = log.getChild("billing").bind(component="billing")

    def charge(self, customer: int) -> None:
        try:
            raise TimeoutError("gateway")
        except TimeoutError:
            self.log.exception("charge failed", customer=customer)


@module(imports=[LoggingModule.for_root(config)], providers=[BillingService])
class AppModule:
    pass


app = LaurenFactory.create(AppModule)
```

Keyword arguments become fields. `message` and, for `error()` and `critical()`, `exc` are
parameter names, so they cannot be used as field names.

## Build the configuration from settings

Use `for_root_async()` when the configuration depends on other providers. `injects` lists
the factory's parameters in order, `imports` the modules that export them.

```python
from lauren import injectable, module
from lauren_logging import LoggingConfig, LoggingModule, StdlibBackend


@injectable()
class Settings:
    def __init__(self) -> None:
        self.log_level = "INFO"


@module(providers=[Settings], exports=[Settings])
class CoreModule:
    pass


async def make_config(settings: Settings) -> LoggingConfig:
    return LoggingConfig(backend=StdlibBackend(), level=settings.log_level)


LogModule = LoggingModule.for_root_async(
    make_config, injects=[Settings], imports=[CoreModule]
)
```

## Test what was logged

```python
from lauren_logging import LoggingConfig, LoggingService

config, captured = LoggingConfig.for_testing()
LoggingService(config).info("item created", name="widget")

assert captured.messages() == ["item created"]
assert captured.find("created")[0].extra == {"name": "widget"}
```

## Shut down

The service flushes its backend when the application shuts down, so records waiting in a
`QueueBackend` are written. It does not close the backend, because several applications in
one process may share it; call `LoggingService.close()` (or the backend's own `close()`)
if you need the file handle or the thread released.
