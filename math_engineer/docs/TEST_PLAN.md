# ПМИ CODEX-MATH-001
Независимый oracle для лабораторного бинарного поиска: перебор слева направо; возвращает минимум индексов совпадения или -1. Кейсы заранее сформированы из контракта, не из кода. Проверяем пустой список, начало/конец, отсутствие, повтор, отрицательные, один элемент.
| ID | Критерий | Метод |
|---|---|---|
| T01 | Валидация контракта/cases, дубли, неполное покрытие | unittest |
| T02 | Retrieval: только reviewed/public, точные ссылки, детерминизм | unittest |
| T03 | Остановка при отсутствующих источниках/выдуманной ссылке | unittest |
| T04 | Нельзя сгенерировать без согласованного SHA-256 | unittest |
| T05 | Изменённый oracle/контракт/пакет детектируется | unittest |
| T06 | Модель не получает ожидаемые значения; не исполняется ответ | unittest |
| T07 | Независимый oracle, выявление дефектной реализации | unittest на доверенном fixture |
| T08 | Реальный Ollama, измерение качества и скорости | NOT_RUN до локального запуска |
| T09 | Docker-изоляция и проверка кандидата | NOT_RUN до локального запуска |
| T10 | POLYGON/независимая оценка, 5 dev/10 holdout | NOT_RUN |
RED: тесты до реализации; проверяем смысловую мутацию (возврат произвольного индекса при дублях). GREEN: доверенная эталонная реализация. Это не доказательство профессиональной квалификации. Не менять oracle ради успешного теста.

Notes: R1/R3 case links are trace tags only; finite functional cases cannot verify complexity, input validity for arbitrary tasks or absence of hidden side effects. The lab independently enumerates 3,234 input/target pairs against a linear oracle. Evidence/mutant-red.txt records a deliberately faulty last-match implementation failing the same fixed oracle. Initial red.txt is an expected missing-module bootstrap, not a behavioral RED by itself. Qualification tests must be separate and controlled by an independent reviewer.
