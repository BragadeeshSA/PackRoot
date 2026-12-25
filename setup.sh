#!/bin/sh
# Fetches the token library used only for the comparison (OpenZeppelin Contracts 5.4.0, MIT licence).
set -e
mkdir -p lib/openzeppelin
f=$(npm pack @openzeppelin/contracts@5.4.0 --silent)
tar xzf "$f" --strip-components=1 -C lib/openzeppelin
rm "$f"
