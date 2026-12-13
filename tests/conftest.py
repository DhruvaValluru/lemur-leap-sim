import importlib
import inspect

import pytest


def check_module(name, signatures):
    """Import leapsim.<name> and check each function exists with the given parameter names."""
    mod = importlib.import_module(f"leapsim.{name}")
    for func, params in signatures.items():
        f = getattr(mod, func)
        assert callable(f), f"{name}.{func} is not callable"
        assert list(inspect.signature(f).parameters) == params, f"{name}.{func} signature"
    return mod


@pytest.fixture
def check():
    return check_module
