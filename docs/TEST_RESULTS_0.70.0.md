# VICE AI 0.70.0-dev — test results

Date: 2026-11-27

## SQLCipher/database routing tests
Commands:
- `python -m unittest tests.test_sqlcipher_backend tests.test_database_encryption_routing -v`
- `python -m unittest tests.test_encrypted_database_backup tests.test_security_settings tests.test_config_encryption_flag -v`

Result: included in full suite; SQLCipher-specific tests use a mocked driver. Coverage includes key validation, migration guard, source integrity, staging/atomic replacement, fail-closed DB routing, encrypted-looking file detection, recovery key installation, config persistence, SQLCipher encrypted backup export and refusal of plaintext backups.

## Full Python regression suite
Command: `python -m unittest discover -s tests -v`  
Result: **222 passed, 0 failed**.

## Static validation
`python -m compileall -q main.py vice tests` passed.

## Environment limitations
- `sqlcipher3==0.6.5` could not be downloaded in this environment.
- Real SQLCipher connection, export, serialize and restore operations were not executed.
- Windows DPAPI, ACLs, wireless controls, monitor layouts, toast notifications and app monitoring were not executed on Windows.
- Android Gradle build and physical-device tests remain pending.

## Security boundary
Database encryption is OFF by default. `/encryptdb` must not be used until the real SQLCipher wheel and migration/restore workflow are validated on Windows. This is a development build, not a production security release.
