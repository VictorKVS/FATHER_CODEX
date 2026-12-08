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

## v0.2 — контролируемый эксперимент CODEX-MATH-002
[Методика и ADR-004](docs/BENCHMARK.md) · [5 задач / 30 эталонов](labs/catalog.json) · [карточки](labs/sources.json).
Сравниваем `plain`, `prompt` и `rag` в одном workflow. В двух первых RAG отключён намеренно; в третьем обязательны разрешённые источники. Новый код фиксирует digest установленной модели, версию Ollama, параметры и доступные серверные метрики; при смене идентичности останавливается. Реальный запрос требует локального сервера и уже установленной модели.
```powershell
python -m unittest discover -s tests -v
ollama list
python benchmark.py prepare --root runs/qwen-trial-01 --task LAB-BINARY-001 --mode rag --model qwen3:8b
```
После ручного ревью пакета и подстановки напечатанного SHA-256:
```powershell
python agent.py implement --run runs/qwen-trial-01/LAB-BINARY-001/rag --model qwen3:8b --approve <SHA-256>
```
Только на выделенном стенде с проверенным локальным Docker-образом и после ревью кандидата:
```powershell
python agent.py verify --run runs/qwen-trial-01/LAB-BINARY-001/rag --image python:3.10-slim
python benchmark.py report --root runs/qwen-trial-01
```
Повторить для всех пяти задач и трёх режимов; для каждой новой серии/модели использовать отдельный root. Отчёт показывает NOT_RUN вместо выдуманных процентов. Общая доля успешных функциональных случаев рассчитывается лишь при 15 полных сопоставимых записях с одинаковыми моделью и образом Docker; она не доказывает сложность, безопасность, профессиональную компетентность или причинность RAG. Хеши и проверки отчёта не защищают от владельца, переписывающего все файлы; независимое ревью обязательно.

[Фактические тесты v0.2](evidence/v0.2-tests.txt) · [Отчёт до запуска моделей](evidence/v0.2-unrun-report.json).
Предыдущий `evidence/manifest.json` относится к v0.1 (коммит 0179137cd0facce01974138f5a35da356a0fa85e), не к обновлённому набору файлов. Текущий хеш-реестр — `evidence/v0.2-manifest.json`. Старые артефакты сохранены как история.
