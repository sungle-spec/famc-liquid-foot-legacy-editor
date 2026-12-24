"""Our model vs. recorded answers from the original editor's own Java classes.

The vectors hold synthetic random input and what FAMC's code did with it; regenerate them with
scripts/oracle/compare.py --write. No JAR or Java needed here."""
import json

import pytest

from lflegacy.codec.frame import Frame
from lflegacy.model.blank import blank_values

from .conftest import FIXTURES_DIR
from .oracle_map import JAVA_CLASS, apply_setter, canonical, read_getters

VECTORS = json.loads((FIXTURES_DIR / "oracle_vectors.json").read_text())


@pytest.mark.parametrize("vec", VECTORS["get"], ids=lambda v: JAVA_CLASS[v["type"]])
def test_every_field_reads_like_the_original(vec):
    frame = Frame.new(vec["type"], 0, list(bytes.fromhex(vec["values"])))
    assert read_getters(frame) == vec["expect"]


@pytest.mark.parametrize("vec", VECTORS["set"], ids=lambda v: f"{JAVA_CLASS[v['type']]}.{v['set']}{v['args']}")
def test_every_setter_writes_the_same_bytes_as_the_original(vec):
    got = apply_setter(vec["type"], list(bytes.fromhex(vec["values"])), vec["set"], vec["args"])
    assert bytes(got).hex() == vec["expect"]


@pytest.mark.parametrize("type_", sorted(VECTORS["blank"]))
def test_blank_records_match_the_original(type_):
    t = int(type_)
    assert bytes(canonical(t, blank_values(t))).hex() == VECTORS["blank"][type_]
