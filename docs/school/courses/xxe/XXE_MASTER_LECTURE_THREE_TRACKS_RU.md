---
id: FATHER-CYBERED-M1-L04-XXE
title: "XXE-инъекции — лекция и три инженерные практики"
version: "0.1"
language: ru
created: 2026-11-29
source_video: "M1_A_Ls4_XXE-инъекции_V2_MST.mp4"
source_video_status: "ATTACHED_NOT_TRANSCRIBED"
status: "DRAFT_NOT_QUALIFIED"
tracks: [developer, devsecops, pentester]
cwe: CWE-611
target: SecGraph
---

# XXE-инъекции: лекция и три инженерные практики

> **Принцип разделения источников:** видеолекция CyberED приложена пользователем, но её речь и кадры пока не извлечены. Этот документ — **самостоятельная авторская лекция по проверенным внешним источникам**, а не стенограмма или пересказ конкретных утверждений преподавателя. При появлении транскрипции добавить отдельную часть `VIDEO_NOTES.md`, сопоставить источники и версии. Тесты не выполнены, статусы PASS отсутствуют.

## Содержание
1. Что такое XML, DTD и сущности
2. Что такое XXE и какие условия необходимы
3. Отличие XXE от SSRF
4. Developer: проектирование защищённого XML API
5. DevSecOps: CI/CD, SAST, SCA, DAST и evidence
6. Pentester: разрешённая методика обнаружения
7. Матрица лабораторных испытаний
8. Источники и карточка SecGraph

## 1. Основы XML и DTD

XML — текстовый формат представления структурированных данных. Его используют в SOAP, интеграциях, электронных документах и форматах файлов. Пример:

```xml
<?xml version="1.0"?>
<document><id>42</id><title>Report</title></document>
```

DTD (*Document Type Definition*) может определять сущности. Например:

```xml
<?xml version="1.0"?>
<!DOCTYPE document [<!ENTITY owner "FATHER">]>
<document><title>&owner;</title></document>
```

Парсер, которому разрешено раскрывать внутренние сущности, может заменить `&owner;` на `FATHER`. Существуют также **внешние** сущности с ссылками на внешние ресурсы. Если парсер принимает недоверенный XML и без ограничения загружает такие ресурсы, появляется риск **XXE (XML External Entity injection)**.

**Ключевая первопричина:** недоверенный XML влияет на полномочия парсера обращаться к файловой системе и сети.

## 2. Варианты и последствия

- **File disclosure:** чтение локального файла, доступного процессу парсера, при разрешённом файловом URI.
- **XXE → SSRF:** обращение из сервера к сетевому ресурсу через разрешение внешней сущности.
- **Blind XXE:** взаимодействие происходит, но содержимое ответа не возвращается в основном HTTP-ответе; обнаружение может потребовать OAST.
- **Resource exhaustion:** чрезмерное раскрытие сущностей и вычислительно тяжёлые XML-документы могут расходовать ресурсы. Это семейство проблем связано с обработкой XML, но не каждый DoS является собственно XXE.

**SSRF и XXE не одно и то же:** XXE — дефект настройки XML-парсера; SSRF — дефект контроля назначения серверного сетевого запроса. XXE при определённых условиях становится способом инициировать SSRF.

## 3. Developer: безопасный XML API

**Задание DEV-XXE-001:** FastAPI получает XML документ в `POST /import/xml`, принимает ограниченный размер и строго заданную структуру, отказывает в обработке DTD и опасных сущностей.

```python
from fastapi import FastAPI, HTTPException, Request
from defusedxml import ElementTree as ET
from defusedxml.common import DefusedXmlException
from xml.etree.ElementTree import ParseError

app = FastAPI()

@app.post("/import/xml")
async def import_xml(request: Request):
    data = await request.body()  # учебный пример: production требует лимита до чтения
    if len(data) > 64 * 1024:
        raise HTTPException(413, "XML too large")
    try:
        root = ET.fromstring(data)
    except (DefusedXmlException, ParseError):
        raise HTTPException(400, "Invalid XML")
    if root.tag != "document":
        raise HTTPException(422, "Unexpected root")
    return {"status": "accepted"}
```

Параметры production-сервиса: ограничения body на ingress/прокси/ASGI до загрузки в память; schema validation; ограничения глубины и размера; авторизация; безопасные журналы; отсутствие разрешений на чтение чувствительных файлов; egress deny-by-default.

Для `lxml` избегать небезопасной комбинации `load_dtd=True, resolve_entities=True, no_network=False`. Не считать отключение сети единственной защитой от локальных файлов и XML entity expansion.

**Тесты разработчика:**
- корректный XML → принят;
- синтаксически неверный XML → 400;
- неизвестная корневая структура → 422;
- XML с DTD → отклонён;
- документ с внешней сущностью → отклонён, нет чтения файла и сетевого соединения;
- тело превышает установленный предел → 413 до опасной обработки;
- XML с большой глубиной/нагрузкой → ограниченная обработка.

## 4. DevSecOps: контроль поставки

**Задание DEVSECOPS-XXE-001:** PR с изменениями XML-парсера не должен пройти без тестов и review.

Производственная линия:
```text
Source -> SAST (Semgrep/CodeQL) -> dependency checks -> pytest security
       -> test deployment -> DAST/OAST controlled checks -> evidence -> release gate
```

Что проверять:
1. Использование функций XML-парсинга и их реальных конфигураций (важны конкретные библиотека/версия).
2. Появление DTD, resolve_entities, XInclude и небезопасных настроек.
3. Версии парсеров и системных библиотек; SBOM и известные advisory.
4. Позитивные/негативные тесты XML, включая запрет внешних обращений.
5. Сетевые ограничения для подов Kubernetes; NetworkPolicy должна поддерживаться CNI и подтверждаться интеграционным тестом.
6. Результаты в защищённом хранилище evidence; хранение секретов из логов недопустимо.

**Условие gate:** блокировать нарушение подтверждённых требований и провал тестов, но не объявлять защиту доказанной исключительно по зелёному SAST.

## 5. Pentester: разрешённая методика обнаружения

**Задание PENTEST-XXE-001:** на собственном стенде или учебной платформе:
1. Зафиксировать разрешённый scope.
2. Найти ввод XML: SOAP, REST, SVG, файловые импорты, XML-конвертеры.
3. Отправить корректный базовый XML; задокументировать маршрут и ответ.
4. В учебном стенде проверить поддержку DTD и внутренней сущности с безвредным маркером.
5. Если есть основания, отдельно проверить внешнюю сущность, указывающую **только на собственный тестовый ресурс**, с уникальным токеном.
6. Различить DNS lookup, TCP и HTTP; отсутствие события не доказывает абсолютную безопасность.
7. Сопоставить HTTP/системные логи; не делать вывод о чтении секретов лишь по наличию callback.
8. Описать первопричину, риски и точные условия воспроизведения.
9. После исправления повторить тесты и подтвердить отсутствие запрещённых соединений.

Пример теста **только на внутреннюю сущность** (не доказательство внешней XXE):
```xml
<?xml version="1.0"?>
<!DOCTYPE document [<!ENTITY mark "LAB_MARKER">]>
<document>&mark;</document>
```

При строгом запрете DTD документ должен быть отклонён. Если маркер раскрывается, это показывает работу внутренних сущностей, но ещё не подтверждает доступ к файлам или сетевым адресам.

## 6. POLYGON: матрица квалификации (план, не результаты)

| Test ID | Проверка | Ожидаемый безопасный исход |
|---|---|---|
| XXE-001 | Valid XML | Успешная обработка |
| XXE-002 | Malformed XML | Ошибка валидации |
| XXE-003 | Internal DTD entity | Отклонение DTD |
| XXE-004 | External file entity на безопасный временный тестовый файл | Нет чтения/раскрытия |
| XXE-005 | External HTTP entity на локальный OAST | Нет исходящего соединения |
| XXE-006 | XML body oversize | Ранний отказ |
| XXE-007 | Resource expansion stress within controlled limits | Ограниченное потребление ресурсов |
| XXE-008 | Неверная структура | Отказ по схеме |
| XXE-009 | Изменение конфигурации парсера в PR | Контроль регрессии |
| XXE-010 | Egress deny policy в Kubernetes | Проверенный запрет сетевого выхода |

**Статус всех испытаний:** NOT_RUN, evidence отсутствует. Финальный статус урока: DRAFT_NOT_QUALIFIED.

## 7. Квалификационные требования

**Developer:** безопасно реализует XML импорт, негативные и позитивные тесты, объясняет различие entity/DTD/XXE.

**DevSecOps:** воспроизводимо запускает проверки, проверяет покрытие правил, фиксирует отчёты, проверяет egress и policy enforcement.

**Pentester:** самостоятельно обнаруживает и классифицирует уязвимость в контролируемом стенде, различает наблюдение и доказательство, оформляет отчёт и ретест.

## 8. Ссылки на первоисточники

1. OWASP — [XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html) — защитная конфигурация парсеров.
2. OWASP — [XML Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_Security_Cheat_Sheet.html) — угрозы XML и защита.
3. PortSwigger — [XXE](https://portswigger.net/web-security/xxe) — методика обнаружения и лаборатории.
4. PortSwigger — [Blind XXE OAST Lab](https://portswigger.net/web-security/xxe/blind/lab-xxe-with-out-of-band-interaction) — работа с наблюдаемыми взаимодействиями.
5. MITRE — [CWE-611](https://cwe.mitre.org/data/definitions/611.html) — официальная классификация.
6. OWASP WSTG — [Testing XML Injection](https://wstg.owasp.org/latest/11-Injection/06-XML_Injection/) — практическая процедура тестирования.

## 9. SecGraph knowledge record (проект)

```yaml
id: FATHER-CYBERED-M1-L04-XXE
topic: XXE
cwe: CWE-611
source_video_status: ATTACHED_NOT_TRANSCRIBED
source_lecture_status: EXTERNAL_SOURCES_BASED
tracks: [developer, devsecops, pentester]
tests_status: NOT_RUN
links:
  - [XXE, may_enable, SSRF]
  - [safe_xml_parser, mitigates, CWE-611]
  - [DTD_processing, prerequisite_in_many_cases, XXE]
  - [OAST, helps_detect, blind_XXE]
  - [CI_security_gate, tests, XML_parser_configuration]
```

## 10. Provenance и дальнейшая работа

Файл учебный, не лицензированный перевод CyberED. Никакой текст видео не приписывается преподавателю. Тесты, релизные подписи, SHA-256 артефактов, SBOM и импорт в SecGraph требуют отдельного выполнения и evidence. Следующая версия должна содержать фактическую транскрипцию видео с таймкодами, полные Docker-примеры и выполненные протоколы POLYGON.
