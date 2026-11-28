# M2-03 — SADEQ P0: демонстрационная базовая проверка на Windows

**Date:** 2026-11-29 (based on operator session; UTC time not recorded)
**Evidence class:** OPERATOR-PASTED-CONSOLE-LOG / UNVERIFIED-MANIFEST
**Status:** DEMO_BASELINE_PASS / SECURITY_TESTS_NOT_RUN / NOT_QUALIFIED
**Source of observations:** PowerShell transcript supplied by operator in conversation (no raw file, screenshot or cryptographic signature).

## Object and constraints
- Local directory: `G:\1\FATHER_CODEX\SADEQ_MVP_P0_SLICE_001`.
- Isolated Python environment: `C:\Users\1\AppData\Local\FATHER\venvs\sadeq-p0\Scripts\python.exe`.
- Python interpreter indicated earlier: `Python 3.12.10`.
- SADEQ code: prototype FastAPI+SQLite; `X-Demo-*` HTTP headers are DEMO AUTH, not verified authentication.
- No assertion of official/security qualification. Exact source archive hash, file hashes, module git provenance, and environment manifest have not yet been captured on the Windows machine.

## Observed commands and output
```powershell
& $python -m pip install -r .\requirements.txt
& $python -m pytest -q -p no:cacheprovider
Write-Host "TEST_EXIT_CODE=$LASTEXITCODE"
```

Expected pip installation completed successfully, observed:
```text
Successfully installed ... fastapi-0.165.0 ... httpx-0.29.0 ... pydantic-2.14.4 ... pytest-9.2.0 ... starlette-1.10.0 uvicorn-0.55.0
3 passed, 1 warning in 0.68s
TEST_EXIT_CODE=0
```

Test warning:
```text
StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
```

**Assessment:** three existing demo unit/integration tests passed; harmless at this execution, but track compatibility and resolve via supported planned upgrade. Do not change dependency versions merely to suppress a warning without tests.

## Formal qualification limitations
- No signed or trustworthy IdP, cross-tenant BOLA test, verified authorization, UAG enforcement, failure injection, independent DB/tool/audit effects.
- No SAST/DAST or independent POLYGON run.
- Requirements `FR-NEW-02`, `SI-01/02/03` are **NOT YET VALIDATED** for production profile.
- No official assessment, acceptance or release decision.
- Runtime dependencies were installed by ranges; exact versions should be frozen with `pip freeze`, version info and artifact hashes.

## Next gate — M2-04
Collect read-only source file SHA256, Python/pip freeze, repo status and dependency compatibility warning. Do not push secrets, local user paths, or full environment variables to public GitHub. Then freeze exact API-001 security method and write red tests against approved expectations.
