"""Resolve optional Trend persistence from an already selected downstream cache."""

from inspect import Parameter, signature
from pathlib import Path


INHERIT_TREND_CACHE = object()


def resolve_trend_cache_directory(directory=INHERIT_TREND_CACHE, *, store=None,
                                  cache_path=None, receipt_store=None):
    """Inherit only an explicit persistence location; ``None`` disables inheritance."""
    if directory is not INHERIT_TREND_CACHE:
        return directory
    if store is not None:
        return getattr(store, "root", None)
    if cache_path is not None:
        return Path(cache_path).parent
    path = None if receipt_store is None else getattr(receipt_store, "path", None)
    return None if path is None else Path(path).parent


def local_trend_preparation_options(method, directory, *, inherited):
    """Offer inherited persistence only to owners that declare the optional keyword."""
    if directory is None:
        return {}
    if inherited:
        # Inspect the port before calling it: retrying a TypeError could conceal an
        # owner defect or repeat side effects after a partially completed prepare.
        try:
            parameters = signature(method).parameters.values()
        except (TypeError, ValueError):
            return {}
        accepted = any(item.kind is Parameter.VAR_KEYWORD or (
            item.name == "trend_cache_directory" and item.kind in (
                Parameter.POSITIONAL_OR_KEYWORD, Parameter.KEYWORD_ONLY)) for item in parameters)
        if not accepted:
            return {}
    return {"trend_cache_directory": directory}
