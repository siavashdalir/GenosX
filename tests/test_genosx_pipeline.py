from module1_world_engine.pipeline import ordered_modules as _ordered_modules


def test_pipeline_orders_numeric_and_suffixed_module_ids():
    assert _ordered_modules(["7", "3b", "1", "3a", "12", "2"]) == [
        "1", "2", "3a", "3b", "7", "12"
    ]


def test_pipeline_rejects_duplicate_module_ids():
    try:
        _ordered_modules(["1", "1"])
    except ValueError as exc:
        assert "duplicate" in str(exc).lower()
    else:
        raise AssertionError("duplicate module IDs must fail")
