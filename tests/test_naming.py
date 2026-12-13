from custom_components.gomez_group_metering.naming import labels


def test_names():
    assert labels({"a": "Agua fria"}, "meter", "es") == {"a": "Agua fría · Contador"}
    assert labels({"a": "Agua fría"}, "billing", "es") == {
        "a": "Agua fría · Facturación"
    }
    assert labels({"a": "Agua fria"}, "meter", "en") == {"a": "Cold water · Meter"}


def test_repeated_supply_names():
    assert labels({"b": "Agua fria", "a": "Agua fría"}, "meter", "es") == {
        "a": "Agua fría · Contador 1",
        "b": "Agua fría · Contador 2",
    }
