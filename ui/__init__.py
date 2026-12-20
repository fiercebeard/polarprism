"""PolarPrism's display layer, built on Kivy.

Importing this package prepares Kivy before any of its modules load. PolarPrism
parses its own command line and keeps its own logs, so Kivy must leave both
alone.
"""

import os

_KIVY_ENV = (
    ("KIVY_NO_ARGS", "1"),
    ("KIVY_NO_CONFIG", "1"),
    ("KIVY_NO_FILELOG", "1"),
    ("KCFG_KIVY_LOG_LEVEL", "warning"),
)

for _name, _value in _KIVY_ENV:
    os.environ.setdefault(_name, _value)
