# FATHER CODEX — Mathematical Software Engineer v0.1
**Пилот ALINA CODEX / NOT_QUALIFIED.** Исполняемая инженерная линия для небольших чистых Python-функций с JSON-входом/выходом. Не новый ALINA Core. Не автономный production-программист.

## Быстрый старт на Windows (Python 3.10+)
Из папки репозитория:
```powershell
cd math_engineer
python -m unittest discover -s tests -v
python agent.py prepare --demo --run runs/demo-01
```
Откройте `runs/demo-01/design.json`, `task.json`, `cases.json`, `sources.json`. Согласуйте описание, источники, критерии. Скопируйте SHA-256, напечатанный командой prepare, и только после ревью:
```powershell
python agent.py implement --demo --run runs/demo-01 --approve <SHA-256>
```
Результат: candidate.py, candidate-manifest.json. Demo — фиксированная авторская реализация, НЕ результат LLM.

## Реальная локальная модель
При запущенном Ollama с установленной локальной моделью qwen3:8b:
```powershell
ollama list
python agent.py prepare --model qwen3:8b --run runs/llm-01
# После просмотра проекта и oracle, подставить выведенный SHA-256:
python agent.py implement --model qwen3:8b --run runs/llm-01 --approve <SHA-256>
```
Используется localhost /api/chat: [Ollama API](https://github.com/ollama/ollama/blob/main/docs/api.md), без инструментов, облачного API, автозагрузки модели. Ожидаемые ответы не передаются генератору. Для иной задачи создайте task.json, cases.json и sources.json по образцам, задайте их флагами prepare. До кода сформулируйте независимые случаи, ограничения и проверенные источники. Теги модели изменяемы; точный digest и версия Ollama ещё не фиксируются автоматически.

## Испытания кандидата (только на выделенном тестовом стенде)
Код от LLM НЕ запускать напрямую на хосте. Docker Desktop должен быть запущен в Linux container mode и доверенный локальный образ Python уже установлен. Проверьте Docker context; не используйте удалённый/production daemon. Docker — не абсолютная граница. После проверки исходника и на отдельной тестовой машине:
```powershell
docker image ls
python agent.py verify --run runs/llm-01 --image python:3.10-slim
```
Образ не скачивается автоматически. На каждый тест отдельный контейнер с отключённой сетью, read-only bind mount только двух файлов, лимитами, непривилегированным пользователем. Oracle остаётся на хосте. Записываются наблюдения, фактическая команда, время, идентификатор образа, хеши. Даже PASS не означает QUALIFIED. Ручной контроль происхождения образа и проверка кода обязательны. Публичные лабораторные cases — разработочные, не скрытый квалификационный экзамен. Оценка асимптотики и реального отсутствия побочных эффектов требует дополнительных испытаний и анализа.

## Документация и evidence
- [Архитектура, IDEF0/DFD, ADR](docs/ARCHITECTURE.md)
- [ПМИ](docs/TEST_PLAN.md)
- [Доказательства локальных тестов](evidence/green.txt)
- [Реестр книг](profiles/library-register.md) — кандидаты, не индексированные книги.
- [Исходный профиль ALINA](https://github.com/VictorKVS/alina-knowledge-worker/blob/docs/alina-target-architecture-otus-01-30/docs/architecture/FATHER_CODEX_PROMPT_RAG_PROFILE_v0.1.md)
- [FATHER Test Factory](../quality/test_factory/README.md) — общий каталог, интеграция ещё не реализована.
Следующие ворота: подключить ALINA source-card export, независимый POLYGON oracle, эксперимент plain/prompt/prompt+RAG на 5 dev + 10 holdout, CMP03/IN01 после ревизии его BP/LLD/CI. Сейчас не изменяем CMP03 и OTUS MVP.
