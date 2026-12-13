# Contributing

Target develop. Use Python 3.14 and install homeassistant==2026.12.2, pytest,
pytest-asyncio and pytest-cov in an isolated environment. Run
`python -m pytest --cov=custom_components` and repeat with Core 2026.11.0.
The suite uses synthetic data. Only for your own authorized account, run
`python -m scripts.check_account` interactively outside CI to verify discovery and a 14-day sample.
Never save its inputs. See [security](SECURITY.md).
