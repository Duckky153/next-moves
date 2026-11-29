#!/bin/sh
# Every test. No key, no model, no network.
cd "$(dirname "$0")" || exit 1
exec env -u TYPESAFE_API_KEY python3 -m unittest discover -s tests
