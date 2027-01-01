from __future__ import annotations

import pytest

from module1_world_engine.calibration.kepler_dr25_assets import (
    KeplerDR25AcquisitionError,
    _HTTPSOnlySameHostRedirectHandler,
    _same_https_origin,
)


@pytest.mark.parametrize(
    ("original", "candidate", "expected"),
    [
        ("https://exoplanetarchive.ipac.caltech.edu/a", "https://exoplanetarchive.ipac.caltech.edu/b", True),
        ("https://exoplanetarchive.ipac.caltech.edu/a", "https://exoplanetarchive.ipac.caltech.edu:443/b", True),
        ("https://exoplanetarchive.ipac.caltech.edu/a", "http://exoplanetarchive.ipac.caltech.edu/b", False),
        ("https://exoplanetarchive.ipac.caltech.edu/a", "https://evil.example/b", False),
        ("https://exoplanetarchive.ipac.caltech.edu/a", "https://exoplanetarchive.ipac.caltech.edu:8443/b", False),
        ("https://exoplanetarchive.ipac.caltech.edu/a", "https://user@exoplanetarchive.ipac.caltech.edu/b", False),
        ("https://user@exoplanetarchive.ipac.caltech.edu/a", "https://exoplanetarchive.ipac.caltech.edu/b", False),
        ("https://exoplanetarchive.ipac.caltech.edu/a", "https://exoplanetarchive.ipac.caltech.edu:bad/b", False),
    ],
)
def test_same_https_origin_enforces_credential_free_default_port(
    original: str, candidate: str, expected: bool
):
    assert _same_https_origin(original, candidate) is expected


def test_kepler_redirect_handler_rejects_alternate_port():
    handler = _HTTPSOnlySameHostRedirectHandler()
    request = __import__("urllib.request", fromlist=["Request"]).Request(
        "https://exoplanetarchive.ipac.caltech.edu/source"
    )

    with pytest.raises(KeplerDR25AcquisitionError, match="unsafe HTTPS origin"):
        handler.redirect_request(
            request,
            None,
            302,
            "Found",
            {},
            "https://exoplanetarchive.ipac.caltech.edu:8443/redirected",
        )
