# M2-04 — SADEQ P0: инвентаризация среды, совместимости и SHA-256

**Идентификатор:** TF-EVI-M2-04-20261129-01  
**Дата регистрации:** 2026-11-29  
**Источник наблюдений:** журнал PowerShell, переданный оператором  
**Статус:** OPERATOR_REPORTED / NOT_SIGNED / NOT_INDEPENDENTLY_VERIFIED  
**Тип доказательства:** предварительная фиксация тестовой среды; **не** доказательство защищённости SADEQ.

## 1. Среда
- Python `3.12.10`, интерпретатор в отдельной `%LOCALAPPDATA%\FATHER\venvs\sadeq-p0`.
- `python -m pip check` → `No broken requirements found.`
- Базовые тесты M2-03: `3 passed, 1 warning in 0.68s`, `TEST_EXIT_CODE=0`; предупреждение совместимости TestClient с текущим httpx.
- `pip check` **не** является SCA/CVE-аудитом.

## 2. Зафиксированные зависимости (`pip freeze`, предоставлено оператором)
```text
annotated-doc==0.0.7
annotated-types==0.8.0
anyio==4.16.0
certifi==2026.11.20
click==8.5.1
colorama==0.4.6
fastapi==0.165.0
h11==0.16.0
httpcore==1.0.9
httpx==0.29.0
idna==3.20
iniconfig==2.3.1
opentelemetry-api==1.45.2
packaging==26.4
pluggy==1.7.0
pydantic==2.14.4
pydantic_core==2.50.5
Pygments==2.21.0
pytest==9.2.0
starlette==1.10.0
typing-inspection==0.4.5
typing_extensions==4.16.0
uvicorn==0.55.0
```

## 3. Хэши ключевых файлов
| Файл | SHA-256 |
|---|---|
| `SADEQ_MVP_P0_SLICE_001/app/main.py` | `C7D16AEA4102AB571295B7CF7652446471BB1E34C3EAE59D140513A1A165A973` |
| `SADEQ_MVP_P0_SLICE_001/requirements.txt` | `3EFC3E2444D1E362FC4FACAB045A88C4A5C1C814529F8310F7ABB63D0A933774` |
| `SADEQ_MVP_P0_SLICE_001/demo.ps1` | `82204A39A147A68930DB05DD6005BC64199113C7322623B40E2B0F6F214B8448` |
| `SADEQ_MVP_P0_SLICE_001/tests/test_end_to_end.py` | `8E07AC1F7ED2A10060AA8C748C320C35F21E4811C661CEC308EABF98FF9D38D5` |

## 4. Контроль версий и ограничения
```text
?? SADEQ_MVP_P0_SLICE_001/
?? docs/school/media/
?? quality/test_factory/src/test_factory/__pycache__/
?? quality/test_factory/tests/__pycache__/
?? tools/ffmpeg/
```
`SADEQ_MVP_P0_SLICE_001` в локальном Git = untracked. Следовательно, **нет commit-based provenance этих исходников**; коммит FATHER_CODEX сам по себе не идентифицирует содержимое локального SADEQ. `docs/school/media/` и `tools/ffmpeg/` — посторонние каталоги, не должны автоматически попадать в Git.
Не создавать автоматический `git add .` или `git add -A`.

## 5. Критерии перехода к M2-05
- Получить полный перечень файлов восстановленного SADEQ и исключить временные БД, логи, кэши, секреты.
- Зафиксировать зависимостей в отдельном lock/constraints manifest с контрольными суммами.
- Подготовить локальный явный список Git файлов, утвердить границы демо-репозитория и закоммитить только исходники/тесты/контракты осознанным человеческим коммитом.
- Перед security qualification требуется утверждённая ПМИ API-001, зафиксированная версия требований, реальный auth profile и независимые evidence.
**M2-04: ENVIRONMENT_INVENTORY_PASS / PROVENANCE_PENDING.**
