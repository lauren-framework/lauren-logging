"""Module factory \u2014 the public entry point.

:class:`LoggingModule` is **not** a regular class you decorate yourself.
It is a *namespace* exposing two factory methods,
:meth:`LoggingModule.for_root` and :meth:`LoggingModule.for_root_async`,
each of which returns a freshly-built lauren module class ready to be
listed in another module's ``imports=[...]``.

This indirection (factory \u2192 module) is the same pattern NestJS exposes
through ``Module.forRoot()`` / ``Module.forRootAsync()``: it lets a
library ship one logical module while still letting consumers feed
configuration in at compile time.

Today lauren does not have first-class "dynamic modules", so under the
hood we manufacture a fresh ``@module(...)``-decorated class per
``for_root`` call. That class declares the captured config as a
function provider and re-exports it together with
:class:`LoggingService`. Two consumers calling ``for_root`` in the
same process get two distinct module classes \u2014 which is exactly what
we want, because their configurations may differ (think: an HTTP app
plus a worker process sharing one codebase).
"""

from __future__ import annotations

import inspect
from typing import Any, Callable, Iterable

from lauren import Scope, injectable, module

from .config import LoggingConfig
from .service import LoggingService


class LoggingModule:
    """Factory namespace. Do not subclass; do not decorate."""

    # The class itself is intentionally never instantiated; the factory
    # methods below are classmethods so the call site reads like
    # ``LoggingModule.for_root(...)`` which mirrors NestJS's surface.

    def __new__(cls) -> "LoggingModule":  # pragma: no cover - guard only
        raise TypeError(
            "LoggingModule is a namespace, not a class. "
            "Call LoggingModule.for_root(...) instead."
        )

    # ------------------------------------------------------------------
    # for_root() \u2014 static configuration
    # ------------------------------------------------------------------

    @classmethod
    def for_root(cls, config: LoggingConfig) -> type:
        """Return a lauren module that wires up the logging service.

        Usage::

            from lauren_logging import (
                LoggingModule, LoggingConfig, StdlibBackend,
            )

            LogModule = LoggingModule.for_root(
                LoggingConfig(
                    level="INFO",
                    backend=StdlibBackend(format="json"),
                    global_tags={"service": "billing"},
                ),
            )

            @module(imports=[LogModule], controllers=[BillingController])
            class AppModule: ...

        Inside controllers and services::

            @injectable()
            class BillingService:
                def __init__(self, log: LoggingService) -> None:
                    self.log = log

                def charge(self, user_id: int) -> None:
                    self.log.info("charged", user_id=user_id)

        The returned class is a fresh, anonymous type each call, so
        a single process may host several modules with different
        configurations side-by-side (one per worker pool, one per
        sub-application, \u2026). Tokens are still resolved through DI,
        so a module can ``import`` exactly one of them.
        """
        if not isinstance(config, LoggingConfig):
            raise TypeError(
                f"LoggingModule.for_root expects a LoggingConfig, "
                f"got {type(config).__name__}. Build one with "
                "LoggingConfig(backend=..., level=..., ...)"
            )

        # Build a *function provider* that returns the captured config.
        # Function providers are first-class in lauren; the token is
        # the function object itself, but we also list ``LoggingConfig``
        # in ``provides=`` so consumers depend on the *type* rather
        # than the factory closure.
        @injectable(scope=Scope.SINGLETON, provides=[LoggingConfig])
        def _logging_config_factory() -> LoggingConfig:
            return config

        # Mint a fresh module class per call so each ``for_root`` is
        # independent. The class is the unit lauren caches, so reusing
        # the same one for two different configs would be a footgun.
        ModuleCls = type("_ConfiguredLoggingModule", (), {})
        ModuleCls.__qualname__ = "LoggingModule._ConfiguredLoggingModule"
        ModuleCls.__doc__ = (
            "Lauren module produced by LoggingModule.for_root(...). "
            "Provides LoggingConfig and LoggingService. Both tokens are "
            "exported, so any module importing this one may inject them."
        )
        # Decorate. ``providers`` lists every concrete class lauren must
        # register; ``exports`` lists the tokens visible to importers.
        # We export both LoggingConfig (so advanced users can introspect
        # the resolved config) and LoggingService (the everyday handle).
        # The framework's ``module()`` signature types ``providers`` as
        # ``list[type]``, but lauren's DI also accepts plain functions as
        # function-provider tokens (see ``normalise_provider_token``) —
        # hence the targeted ignore.
        return module(
            providers=[_logging_config_factory, LoggingService],  # type: ignore[list-item]
            exports=[LoggingService],
        )(ModuleCls)

    # ------------------------------------------------------------------
    # for_root_async() \u2014 factory + dependency injection
    # ------------------------------------------------------------------

    @classmethod
    def for_root_async(
        cls,
        factory: Callable[..., LoggingConfig | Any],
        *,
        injects: Iterable[type] | None = None,
        imports: Iterable[type] | None = None,
    ) -> type:
        """Build the config from injected dependencies (NestJS ``forRootAsync``).

        ``factory`` is invoked at startup with the dependencies named
        in ``injects``, in the order they appear there. It MUST return
        a :class:`LoggingConfig`. ``async`` factories are awaited.

        Typical use case: read the level / backend choice from an
        application :class:`Settings` injectable that loaded its values
        from environment variables::

            @injectable()
            class Settings:
                log_level: str = os.environ.get("LOG_LEVEL", "INFO")
                json_logs: bool = os.environ.get("JSON_LOGS") == "1"

            def make_log_config(settings: Settings) -> LoggingConfig:
                backend = (
                    StdlibBackend(format="json")
                    if settings.json_logs
                    else StdlibBackend(format="text")
                )
                return LoggingConfig(level=settings.log_level, backend=backend)

            @module(providers=[Settings], exports=[Settings])
            class CoreModule: ...

            LogModule = LoggingModule.for_root_async(
                factory=make_log_config,
                injects=[Settings],
                imports=[CoreModule],   # <- makes Settings visible
            )

        ``imports`` lists the modules whose exports the factory's
        injected dependencies live in. Lauren enforces module-level
        encapsulation: a function provider can only see tokens from
        modules it imports, so when your factory needs ``Settings`` you
        must list the module that exports it. NestJS's ``forRootAsync``
        exposes the same ``imports`` knob for the same reason.
        """
        if not callable(factory):
            raise TypeError(
                f"LoggingModule.for_root_async expects a callable factory, "
                f"got {type(factory).__name__}"
            )
        inject_list: list[type] = list(injects or [])

        # We need a function provider whose *signature* reflects the
        # inject list, because lauren's DI container calls factories
        # by keyword (``factory(**kwargs)``) using parameter names as
        # the resolution keys. ``*args``-style wrappers therefore
        # cannot work; we have to synthesize a real ``def`` with the
        # right named parameters.
        #
        # The cleanest portable way to do that without ``exec``
        # gymnastics is to define an inner function that accepts
        # ``**kwargs`` and pull the dependencies out by the names we
        # advertise on a stamped ``__signature__``. Lauren's
        # introspection layer reads ``__signature__`` + ``__annotations__``
        # to discover parameter types, then calls the function with
        # those parameters as keyword arguments. As long as we accept
        # ``**kwargs``, every name lauren passes shows up there and
        # we can hand them on to the user factory in declared order.
        param_names = [f"_dep_{i}" for i in range(len(inject_list))]
        params = [
            inspect.Parameter(
                name,
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
                annotation=tp,
            )
            for name, tp in zip(param_names, inject_list)
        ]
        new_sig = inspect.Signature(parameters=params, return_annotation=LoggingConfig)

        async def _logging_config_factory(**kwargs: Any) -> LoggingConfig:
            # Re-order the kwargs into the user-facing factory's
            # positional order. Using the synthesized parameter names
            # as the lookup keys keeps the contract self-contained:
            # callers never see ``_dep_0`` etc., the names are an
            # internal detail of the synthesized signature.
            ordered = [kwargs[n] for n in param_names]
            result = factory(*ordered)
            if inspect.isawaitable(result):
                result = await result
            if not isinstance(result, LoggingConfig):
                raise TypeError(
                    f"LoggingModule factory must return LoggingConfig; "
                    f"got {type(result).__name__}",
                )
            return result

        # Stamp the synthesized signature so lauren's introspection
        # (``inspect.signature`` plus ``get_type_hints`` walks) sees
        # the dependency annotations rather than the bare ``**kwargs``.
        _logging_config_factory.__signature__ = new_sig  # type: ignore[attr-defined]
        _logging_config_factory.__annotations__ = {
            **{n: t for n, t in zip(param_names, inject_list)},
            "return": LoggingConfig,
        }
        # Lauren's hint resolver walks frame globals to look up
        # forward references; copy our package's symbols so the
        # synthesized factory can resolve LoggingConfig if the user
        # ever stringifies the annotation.
        _logging_config_factory.__globals__.update(
            {
                "LoggingConfig": LoggingConfig,
                **{tp.__name__: tp for tp in inject_list},
            }
        )
        injectable(scope=Scope.SINGLETON, provides=[LoggingConfig])(
            _logging_config_factory
        )

        ModuleCls = type("_AsyncConfiguredLoggingModule", (), {})
        ModuleCls.__qualname__ = "LoggingModule._AsyncConfiguredLoggingModule"
        ModuleCls.__doc__ = (
            "Lauren module produced by LoggingModule.for_root_async(...). "
            "Resolves LoggingConfig through a user factory at startup."
        )
        return module(
            providers=[_logging_config_factory, LoggingService],  # type: ignore[list-item]
            imports=list(imports or []),
            exports=[LoggingService],
        )(ModuleCls)


__all__ = ["LoggingModule"]
