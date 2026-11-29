"""
WHAT: marks the `hammer` folder as a Python package, a folder Python can import code from.
WHY: without this file, `import hammer.config` would not work.
USED BY: every other Python file in src/hammer.
SAFE TO CHANGE: the version string, when we make a release.
"""

__version__ = "0.0.1"  # Our project version; it must match the version in pyproject.toml.
