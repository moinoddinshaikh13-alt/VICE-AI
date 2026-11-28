# VICE AI 0.63.0-dev — test results

Date: 2026-11-27

## Local vision tests
Command: `python -m unittest tests.test_local_vision -v`  
Result: **7 passed, 0 failed**.

Coverage: local image preprocessing, JPEG output, missing/unsupported image rejection, 20 MB input bound, local client invocation, base64 image payload and 12 MB request bound.

## Full Python regression suite
Command: `python -m unittest discover -s tests -v`  
Result: **134 passed, 0 failed**.

`python -m compileall -q main.py vice tests` passed.

## Static validation
Pending final compile check.

## Environment limitations
The local Ollama vision model is not installed in this build environment. The actual vision inference path was tested with a mocked local HTTP response, not a real model. Windows UI and hardware integration remain untested.

## Security boundary
The image is sent to the configured loopback Ollama endpoint only; no cloud fallback exists. Live SQLite remains plaintext. This is a development build, not a production security release.
