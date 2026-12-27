"""Offline observational-calibration data importers."""
from .lupus_2016 import Lupus2016Catalog, Lupus2016Target, load_lupus_2016

__all__ = ["Lupus2016Catalog", "Lupus2016Target", "load_lupus_2016"]
