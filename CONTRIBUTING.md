# Contributing

Issues and pull requests are welcome. Describe the observed behavior, expected behavior, platform and exact commit. Use fictional requests and disposable tokens when reproducing problems.

From the source checkout:

```sh
python -m unittest discover -s tests -v
```

Keep the relay dependency-free (Python standard library only). Never commit tokens, databases, or private network addresses. See [SECURITY.md](SECURITY.md) for private vulnerability reporting. Do not run Docker smoke tests against a live relay.
