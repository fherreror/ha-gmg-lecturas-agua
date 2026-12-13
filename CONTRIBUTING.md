# Contributing

Target develop. Use Python 3.14 and install homeassistant==2026.12.2, pytest,
pytest-asyncio and pytest-cov in an isolated environment. Run
`python -m pytest --cov=custom_components`.
The suite uses synthetic data. Only for your own authorized account, run
`python -m scripts.check_account` interactively outside CI to verify discovery and a 14-day sample.
Never save its inputs. See [security](SECURITY.md).

Run `mypy --strict custom_components` with the same Core version as CI.
The bundled async client accepts Home Assistant’s session. Keep `py.typed` in the component.
The local checklist describes Marketplace readiness. Core maintains its own `.strict-typing` list.
