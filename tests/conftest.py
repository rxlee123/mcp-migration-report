import copy
from pathlib import Path

import pytest

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def tool(name="t", props=None, required=None, description="Does a thing.", **extra):
    schema = {"type": "object", "properties": props or {}}
    if required is not None:
        schema["required"] = required
    t = {"name": name, "description": description, "inputSchema": schema}
    t.update(extra)
    return t


@pytest.fixture
def examples():
    return EXAMPLES


@pytest.fixture
def mk():
    return tool


@pytest.fixture
def clone():
    return copy.deepcopy
