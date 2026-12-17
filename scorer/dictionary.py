"""Professional terminology, aliases and reviewed competency forms."""
from __future__ import annotations

import hashlib
from pathlib import Path

REVIEWED_COMPETENCIES = (
    (
        "ООП",
        ("ООП", "OOP", "object-oriented programming"),
        (("объектно", "-", "ориентированн(?:ое|ого|ому|ым|ом)", "программировани(?:е|я|ю|ем|и)"),),
    ),
    ("Алгоритмы", ("Алгоритмы", "algorithms"), (("алгоритм(?:ы|ов|ами|ах)",),)),
    ("Структуры данных", ("Структуры данных", "data structures"), (("структур(?:ы|ами|ах)?", "данных"),)),
    (
        "Многопоточность",
        ("Многопоточное программирование", "multithreading", "многопоточность"),
        (("многопоточн(?:ое|ого|ому|ым|ом)", "программировани(?:е|я|ю|ем|и)"),),
    ),
    (
        "Асинхронное программирование",
        ("Асинхронное программирование", "async programming"),
        (("асинхронн(?:ое|ого|ому|ым|ом)", "программировани(?:е|я|ю|ем|и)"),),
    ),
    (
        "Шаблоны проектирования",
        ("Шаблоны проектирования", "design patterns", "паттерны проектирования"),
        (("(?:шаблон|паттерн)(?:ы|ов|ами|ах)", "проектирования"),),
    ),
    (
        "Клиент-серверная архитектура",
        ("Клиент-серверная архитектура", "client-server architecture"),
        (("клиент", "-", "серверн(?:ая|ой|ую)", "архитектур(?:а|ы|е|у|ой)"),),
    ),
    (
        "Архитектура сервисов",
        ("Архитектура сервисов", "service architecture"),
        (("архитектур(?:а|ы|е|у|ой)", "сервисов"),),
    ),
    (
        "Микросервисы",
        ("Микросервисная архитектура", "microservices", "микросервисы"),
        (("микросервисн(?:ая|ой|ую)", "архитектур(?:а|ы|е|у|ой)"),),
    ),
    (
        "Высоконагруженные системы",
        ("Высоконагруженные системы", "highload", "high-load systems", "высоконагруженные приложения"),
        (("высоконагруженн(?:ые|ых|ыми)", "(?:(?:систем|сервис)(?:ы|ов|ами|ах)?|приложени(?:я|й|ями|ях))"),),
    ),
    (
        "Отказоустойчивые системы",
        ("Отказоустойчивые системы", "fault-tolerant systems", "отказоустойчивые приложения"),
        (("отказоустойчив(?:ые|ых|ыми)", "(?:(?:систем|сервис)(?:ы|ов|ами|ах)?|приложени(?:я|й|ями|ях))"),),
    ),
    (
        "Сетевые технологии",
        ("Компьютерные сети", "computer networks"),
        (("компьютерн(?:ые|ых|ыми)", "сет(?:и|ей|ями|ях)"),),
    ),
    (
        "Сетевые протоколы",
        ("Сетевые протоколы", "network protocols"),
        (("сетев(?:ые|ых|ыми)", "протокол(?:ы|ов|ами|ах)"),),
    ),
    ("NoSQL", ("NoSQL",), ()),
    ("asyncio", ("asyncio",), ()),
    ("Cassandra", ("Cassandra", "Apache Cassandra"), ()),
    ("ScyllaDB", ("ScyllaDB", "Scylla DB"), ()),
    ("Очереди сообщений", ("Очереди сообщений", "message queues"), (("очеред(?:и|ей|ями|ях)", "сообщений"),)),
    ("Брокеры сообщений", ("Брокеры сообщений", "message brokers"), (("брокер(?:ы|ов|ами|ах)", "сообщений"),)),
    ("Асинхронные интеграции", ("Асинхронные интеграции",), (("асинхронн(?:ые|ых|ыми)", "интеграци(?:и|й|ями|ях)"),)),
    ("Идемпотентность", ("Идемпотентность", "idempotency"), (("идемпотентност(?:ь|и|ью)",),)),
    (
        "Integration testing",
        ("Интеграционное тестирование", "integration testing", "integration tests"),
        (
            ("интеграционн(?:ое|ого|ому|ым|ом)", "тестировани(?:е|я|ю|ем|и)"),
            ("интеграционн(?:ые|ых|ыми)", "тест(?:ы|ов|ами|ах)"),
        ),
    ),
    ("Mocking", ("Mocking", "mock objects"), (("мок(?:и|ов|ами|ах)",),)),
    ("SLO", ("SLO", "service level objectives"), ()),
    ("Наблюдаемость", ("Наблюдаемость", "observability"), (("наблюдаемост(?:ь|и|ью)",),)),
    ("Трейсинг", ("Трейсинг", "tracing", "трассировка запросов"), (("трейсинг(?:а|ом|е)?",),)),
    ("OpenTelemetry", ("OpenTelemetry", "Open Telemetry"), ()),
    ("Интеграция API", ("Интеграция API", "API integration"), (("интеграци(?:я|и|ю|ей)", "api"),)),
    ("API Gateway", ("API Gateway", "API gateways", "API-шлюз"), ()),
    ("API Management", ("API Management",), ()),
    ("Game development", ("Game development", "gamedev", "геймдев", "разработка игр"), ()),
    ("Векторный поиск", ("Векторный поиск", "vector search"), (("векторн(?:ый|ого|ому|ым|ом)", "поиск(?:а|у|ом|е)?"),)),
    ("Гибридный поиск", ("Гибридный поиск", "hybrid search"), (("гибридн(?:ый|ого|ому|ым|ом)", "поиск(?:а|у|ом|е)?"),)),
    ("Реранкеры", ("Реранкеры", "rerankers", "reranking", "reranker"), (("реранкер(?:ы|ов|ами|ах)?",),)),
    ("Llama", ("Llama", "LLaMA"), ()),
    ("OpenWebUI", ("OpenWebUI", "Open WebUI"), ()),
    ("WebLLM", ("WebLLM",), ()),
    ("MinIO", ("MinIO",), ()),
    ("Marqo", ("Marqo",), ()),
    ("IEC 61131-3", ("IEC 61131-3", "МЭК 61131-3"), ()),
    ("ISaGRAF", ("ISaGRAF",), ()),
    ("STEP 7", ("STEP 7", "Step7"), ()),
    ("PCS 7", ("PCS 7", "PCS7"), ()),
    ("Visual Studio", ("Visual Studio", "MS Visual Studio", "Microsoft Visual Studio", "MSVS"), ((r"msvs(?:\s*20\d{2})",),)),
    ("Reverse Engineering", ("Reverse Engineering", "реверс-инжиниринг", "обратная разработка"), ()),
    ("Таск-трекеры", ("Task tracking", "Task tracker", "Task trackers"),
     ((r"task(?=\s*/\s*bug\s+track(?:ing|ers?))",),)),
    ("Баг-трекеры", ("Bug tracking", "Bug tracker", "Bug trackers"), ()),
    ("Chinese", ("Китайский язык", "Китайского языка", "Китайским языком", "Mandarin Chinese"), ()),
    ("AI-ассистенты", ("AI-ассистент", "AI-ассистентов", "AI-ассистентами", "AI assistants"), ()),
    ("Агентные AI-фреймворки", ("Agentic AI frameworks", "агентных AI-фреймворков", "агентными AI-фреймворками"), ()),
    ("User Understanding", ("понимание пользователей", "понимании пользователей"), ()),
    ("Прикладное машинное обучение", ("Applied ML", "Applied machine learning", "прикладным ML"), ()),
    ("Распределённые системы данных", ("Distributed data systems", "распределёнными системами данных"), ()),
    ("Настройка сетевого оборудования", ("Network equipment configuration", "настройки сетевого оборудования"), ()),
    ("Data Science", ("Data Science", "Наука о данных"), ((r"ds(?=\s*/\s*ml\b)",),)),
    ("Администрирование Linux", ("Linux administration",),
     ((r"администрировани\w*", "linux"), (r"администрировани\w*", "linux", "-", r"сервер\w*"))),
    ("Администрирование сетей", ("Network administration",), ((r"администрировани\w*", "сетей"),)),
    ("Интеграция LLM", ("Интеграции LLM", "LLM integration"), ()),
    ("Архитектура больших данных", ("Архитектура больших данных", "Big Data architecture"),
     ((r"архитектур\w*", r"(?:технологи\w*\s+)?больших", "данных"),)),
    ("Мониторинг сетевого оборудования", ("Мониторинг сетевого оборудования", "Network equipment monitoring"),
     ((r"мониторинг\w*", r"(?:активного\s+)?сетевого", "оборудования"),)),
    ("NetBeans", ("NetBeans", "Apache NetBeans"), ()),
    ("Siemens", ("Siemens",), ()),
    ("Pixhawk", ("Pixhawk",), ()),
    ("Matek", ("Matek",), ()),
    ("PX4", ("PX4",), ()),
    ("ArduPilot", ("ArduPilot",), ()),
    ("GPS", ("GPS",), ()),
    ("IMU", ("IMU",), ()),
    ("PID", ("PID", "ПИД-регулятор"), ()),
    ("ESC", ("ESC",), ()),
    ("Jetson", ("Jetson", "NVIDIA Jetson"), ()),
    ("Raspberry Pi", ("Raspberry Pi",), ()),
    ("STM32", ("STM32",), ()),
    ("CAD", ("CAD", "САПР"), ()),
    ("Компас-3D", ("Компас-3D", "КОМПАС 3D", "Компас3D"), ()),
    ("SolidWorks", ("SolidWorks",), ()),
    ("Fusion 360", ("Fusion 360", "Fusion360"), ()),
    (
        "3D-моделирование",
        ("3D-моделирование", "3D modeling", "3D modelling"),
        (("3d", "-", "моделировани(?:е|я|ю|ем|и)"),),
    ),
    ("3D-печать", ("3D-печать", "3D printing", "3D-принтер", "3D принтер"), (("3d", "-", "печат(?:ь|и|ью)"),)),
    ("ЧПУ", ("ЧПУ", "CNC"), ()),
    ("Пайка", ("Пайка", "soldering"), (("пайк(?:а|и|е|у|ой)",),)),
    ("Диагностика электроники", ("Диагностика электроники",), (("диагностик(?:а|и|е|у|ой)", "электроники"),)),
    (
        "Технические чертежи",
        ("Технические чертежи", "technical drawings"),
        (("техническ(?:ие|их|ими)", "чертеж(?:и|ей|ами|ах)"),),
    ),
    ("Лазерная резка", ("Лазерная резка", "laser cutting"), (("лазерн(?:ая|ой|ую)", "резк(?:а|и|е|у|ой)"),)),
    ("Фрезеровка", ("Фрезеровка", "milling"), (("фрезеровк(?:а|и|е|у|ой)",),)),
    ("Vizrt", ("Vizrt",), ()),
    ("Viz Artist", ("Viz Artist", "VizArtist"), ()),
    ("Unreal Engine", ("Unreal Engine", "UE4", "UE5"), ()),
    ("Photoshop", ("Photoshop", "Adobe Photoshop"), ()),
    ("After Effects", ("After Effects", "Adobe After Effects"), ()),
    ("Cinema 4D", ("Cinema 4D", "Cinema4D"), ()),
    ("3ds Max", ("3ds Max", "3D Studio Max"), ()),
    ("Blender", ("Blender",), ()),
    ("Carrot Broadcast", ("Carrot Broadcast",), ()),
    ("Motion design", ("Motion design", "моушн-дизайн"), ()),
    ("Типографика", ("Типографика", "typography"), (("типографик(?:а|и|е|у|ой)",),)),
    (
        "Оптимизация производительности",
        ("Оптимизация производительности", "performance optimization"),
        (("оптимизаци(?:я|и|ю|ей)", "производительности"), ("оптимизировать", "производительность")),
    ),
    (
        "Разработка пользовательских интерфейсов",
        ("Разработка пользовательских интерфейсов", "UI development"),
        (("(?:разработк|создани)(?:а|и|е|я|ю)", "пользовательских", "интерфейсов"),),
    ),
    ("Командная работа", ("Командная работа", "teamwork"), (("работ(?:а|ы|е|у|ой)", "в", "команде"),)),
    (
        "Аналитические навыки",
        ("Аналитические навыки", "analytical skills"),
        (("аналитическ(?:ие|их|ими)", "навык(?:и|ов|ами|ах)"),),
    ),
    ("Генерация идей", ("Генерация идей", "idea generation"), (("генерировать", "идеи"),)),
    ("Коммуникация", ("Коммуникация", "communication skills", "коммуникативные навыки"), ()),
    ("Внимательность к деталям", ("Внимательность к деталям", "attention to detail"), ()),
    ("Тайм-менеджмент", ("Тайм-менеджмент", "time management", "управление временем"), ()),
    # Literal competencies reviewed on the 35-document development archive.
    ("Базы данных", ("базы данных", "баз данных", "базами данных", "databases", "БД"), ()),
    ("Бенчмаркинг", ("бенчмаркинга", "benchmarking"), ()),
    ("Kubernetes Pod", ("kubernetes pods",), ()),
    ("Kubernetes Deployment", ("kubernetes deployments",), ()),
    ("Kubernetes Service", ("kubernetes services",), ()),
    ("Airflow operators", ("операторы airflow", "операторов airflow"), ()),
    ("SQL VIEW", ("sql views", "представления sql", "представлений sql"), ()),
    ("SQL-функции", ("sql functions", "sql-функций", "sql-функциями"), ()),
    ("systemd", (), ()),
    ("Процессы Linux", ("linux processes", "процессами linux"), ()),
    ("Чтение логов", ("анализ логов", "чтения логов", "log reading"), ()),
    ("Диагностика контейнеров", ("диагностики контейнеров", "container troubleshooting", "почему контейнер упал"), ()),
    ("Администрирование Windows", ("windows administration", "администрирование windows-серверов"),
     ((r"администрировани\w*", r"(?:сервер\w*\s+и\s+рабочих\s+станций\s+)?windows"),)),
    ("Администрирование сетевого оборудования", ("network equipment administration", "администрирования сетевого оборудования"),
     ((r"администрировани\w*", r"(?:активн\w*\s+)?сетев\w*", r"оборудовани\w*"),)),
    ("Автоматизация администрирования", ("автоматизации административных задач", "automation of administration",
                                          "автоматизации процессов настройки и управления серверами"), ()),
    ("Автоматизация скриптами", ("автоматизация с помощью скриптов", "script automation"), ()),
    ("Безопасность систем", ("обеспечения безопасности систем", "system security"), ()),
    ("Мониторинг инфраструктуры", ("мониторинга инфраструктуры", "infrastructure monitoring"), ()),
    ("Облачные провайдеры", ("облачными провайдерами", "российскими облачными провайдерами", "cloud providers"), ()),
    ("Grafana Stack", (), ()),
    ("ML-инфраструктура", ("ml-инфраструктуры", "ml infrastructure"), ()),
    ("Очереди задач", ("очередей задач", "task queues"), ()),
    ("Инференс моделей", ("инференса моделей", "model inference"), ()),
    ("Монолитная архитектура", ("монолитной архитектуры", "монолита", "monolithic architecture"), ()),
    ("UX/UI", ("UI/UX", "UX UI", "UI UX"), ()),
    ("Revit API", (), ()),
    ("Работа с PDF", ("работать с pdf", "работы с pdf", "pdf processing"), ()),
    ("Сметы", ("сметами", "сметной документацией", "cost estimates"), ()),
    ("Автоматизация проектной документации", ("автоматизации проектной документации",), ()),
    ("Защита API", ("защиты api", "api security"), ()),
    ("Сетевое взаимодействие", ("сетевого взаимодействия", "network communication"), ()),
    ("Frontend-разработка", ("frontend-разработке", "frontend development", "фронтенд-разработка"), ()),
    ("Разработка веб-сервисов", ("разработки веб-сервисов", "web service development"), ()),
    ("Оптимизация веб-сервисов", ("оптимизации веб-сервисов", "web service optimization"), ()),
    ("Поддержка веб-сервисов", ("поддержки веб-сервисов", "web service support"), ()),
    ("Планирование локальных сетей", ("планирования локальных сетей", "LAN planning"), ()),
    ("Обслуживание локальных сетей", ("обслуживания локальных сетей", "LAN maintenance"), ()),
    ("Переопределение методов", ("method overriding", "переопределения методов"), ()),
    ("Проектирование систем", ("проектирования систем", "systems design"), ()),
    ("Беспроводная связь", ("беспроводной связи", "wireless communications"), ()),
    ("Серверное оборудование", ("серверного оборудования", "server hardware"), ()),
    ("Сетевые протоколы", ("сетевых протоколов", "network protocols"), ()),
    ("Телекоммуникации", ("телекоммуникаций", "telecommunications"), ()),
    ("Средства связи", ("средств связи", "communications equipment"), ()),
    ("Широкополосный радиодоступ", ("широкополосного радио доступа", "широкополосного радиодоступа"), ()),
    ("Производственная санитария", ("производственной санитарии", "occupational hygiene"), ()),
    ("Охрана труда", ("охраны труда", "occupational safety"), ()),
    ("Пожарная безопасность", ("пожарной безопасности", "противопожарной защиты", "fire safety"), ()),
    ("Облачные технологии", ("облачных технологий", "cloud technologies"), ()),
    ("Пунктуальность", ("пунктуальности", "punctuality"), ()),
    ("Доброжелательность", ("доброжелательности",), ()),
    ("Многозадачность", ("многозадачности", "multitasking"), ()),
    ("Целеустремлённость", ("целеустремленности", "целеустремленный"), ()),
    ("Координация взаимодействия", ("координировать взаимодействие", "координации взаимодействия"), ()),
    ("Yii2", ("Yii 2",), ()),
    ("Symfony", (), ()),
    ("Анализ данных", ("анализа данных", "анализом данных", "data analysis"), ()),
    ("Математическая статистика", ("математической статистики", "мат. статистики", "mathematical statistics"), ()),
    ("Прогнозирование", ("прогнозирования", "forecasting"), ()),
    (
        "Кросс-функциональное взаимодействие",
        ("кросс-функционального взаимодействия", "cross-functional collaboration"),
        (),
    ),
    ("Системный дизайн", ("системного дизайна", "system design"), ()),
    ("Проектирование баз данных", ("проектирование структуры хранения данных",), ()),
    ("Контроль версий", ("контроля версий", "системы контроля версий", "version control"), ()),
    ("Бизнес-процессы", ("бизнес-процессов", "бизнес процессы", "business processes"), ()),
    ("Сбор требований", ("сбора требований", "requirements elicitation"), ()),
    ("Пользовательские истории", ("пользовательских историй", "user stories"), ()),
    ("Сценарии использования", ("сценариев использования", "use cases"), ()),
    ("Хранимые процедуры", ("хранимыми процедурами", "хранимых процедур", "stored procedures"), ()),
    ("Веб-приложения", ("веб-приложений", "веб приложений", "web applications"), ()),
    ("Криптография", ("криптографии", "cryptography"), ()),
    ("Threat Modeling", ("моделирование угроз", "моделирования угроз", "threat modelling"), ()),
    ("Безопасность ПО", ("безопасности по", "безопасность программного обеспечения", "software security"), ()),
    ("Облачная инфраструктура", ("облачной инфраструктуры", "cloud infrastructure"), ()),
    (
        "Распределённые вычисления",
        ("распределенные вычисления", "распределенных вычислений", "distributed computing"),
        (),
    ),
    ("Кроссбраузерная вёрстка", ("кроссбраузерная верстка", "кроссбраузерной верстки", "cross-browser layout"), ()),
    ("Flexbox", ("flex", "css flexbox"), ()),
    ("CSS Grid", ("grid", "css grid layout"), ()),
    ("Composition API", (), ()),
    ("UIKit", (), ()),
    ("Swift Concurrency", (), ()),
    ("GCD", ("grand central dispatch",), ()),
    ("Kotlin Coroutines", ("kotlin coroutines", "котлин корутины"), ()),
    ("npm", (), ()),
    ("Yarn", (), ()),
    ("Unix", ("*nix",), ()),
    ("Huawei", (), ()),
    ("IGMP", (), ()),
    ("BGP", (), ()),
    ("PIM", (), ()),
    ("СКЗИ", ("средства криптографической защиты информации",), ()),
    ("Системное мышление", ("системного мышления", "systems thinking"), ()),
    ("Композиция", ("композиции", "visual composition"), ()),
    ("Работа в сжатые сроки", ("работать в сжатые сроки", "работа в условиях сжатых сроков"), ()),
    ("Скрипты Vizrt", ("скриптов vizrt",), ()),
    ("Сборка БПЛА", ("сборки и запуска кастомных бпла", "сборки бпла"), ()),
    ("Конструкция БПЛА", ("конструкции мультироторных", "конструкции беспилотных летательных аппаратов"), ()),
    ("Разработка БПЛА", ("разработки бпла", "разработке бпла", "разработка дронов"),
     ((r"разработк\w*", r"(?:(?:нестандартн|кастомн|специализированн)\w*\s+)?(?:бпла|дронов)"),)),
    ("Интеграция датчиков", ("интеграции датчиков",), ()),
    ("Интеграция наземной станции", ("интеграции наземной станции", "интеграции с наземной станцией"),
     ((r"интеграци\w*", r"(?:(?:бпла|дронов)\s+)?с", "наземной", r"станци\w*(?:\s+управления)?"),)),
    # General vocabulary reviewed separately from the diagnostic references.
    ("Резервное копирование", ("резервного копирования", "backup", "бэкап"), ()),
    ("Операционные системы", ("операционных систем", "операционными системами", "operating systems"), ()),
    ("SQL-запросы", ("sql запросы", "sql-запросов", "sql-запросами", "sql queries"), ()),
    ("Аналитические функции SQL", ("SQL analytic functions",), ()),
    ("API-контракты", ("API contracts", "API-контрактов", "API-контрактами"), ()),
    ("Метрики производительности", ("performance metrics", "метрик производительности", "метриками производительности"), ()),
    ("Доработка прототипов", ("доработки прототипов", "дорабатывать прототипы"),
     ((r"(?:доводи(?:ть|т|ли)|доведени\w*)", r"прототип\w*", "до", "рабочего", "состояния"),)),
    ("Анализ требований", ("анализа требований", "анализировать требования", "requirements analysis"), ()),
    ("Декомпозиция задач", ("декомпозиции задач", "декомпозировать задачи", "task decomposition"), ()),
    ("Отладка", ("отладки", "debugging"), ()),
    ("Профилирование", ("профилирования", "profiling"), ()),
    ("Документирование", ("документирования", "документировать", "documentation"), ()),
    ("Архитектура приложений", ("архитектуры приложений", "application architecture"), ()),
    ("Сетевое программирование", ("сетевого программирования", "network programming"), ()),
    ("Низкоуровневое программирование", ("низкоуровневого программирования", "low-level programming"), ()),
    ("Сборка проектов", ("сборки проектов", "build systems"), ()),
    ("Сборка мусора", ("сборки мусора", "garbage collection", "gc"), ()),
    ("Управление памятью", ("управления памятью", "memory management"), ()),
    ("Оптимизация запросов", ("оптимизации запросов", "оптимизировать запросы", "query optimization"), ()),
    ("Управление рисками", ("управления рисками", "risk management"), ()),
    ("Переговоры", ("вести переговоры", "переговорного процесса", "переговорный процесс", "negotiation"), ()),
    ("Менторинг", ("менторинга", "наставничество", "mentoring"), ()),
    ("Стрессоустойчивость", ("стрессоустойчивый", "stress tolerance"), ()),
    ("Организованность", ("организованный", "самоорганизация", "self-organization"), ()),
    ("Принятие решений", ("принимать решения", "decision making", "decision-making"), ()),
    ("Презентационные навыки", ("проводить презентации", "presentation skills"), ()),
    ("Функциональное тестирование", ("функциональных тестов", "функциональные тесты", "functional testing"), ()),
    ("Регрессионное тестирование", ("регрессионного тестирования", "регрессионные тесты", "regression testing"), ()),
    ("Тест-дизайн", ("тест дизайна", "test design"), ()),
    ("Тест-кейсы", ("тест кейсы", "тест-кейсов", "test cases"), ()),
    ("Блокировки", ("блокировок", "locking"), ()),
    ("Репликация", ("репликации", "replication"), ()),
    ("Шардирование", ("шардинга", "sharding"), ()),
    ("Виртуализация", ("виртуализации", "virtualization"), ()),
    ("Маршрутизация", ("маршрутизации", "routing"), ()),
    ("Коммутация", ("коммутации", "switching"), ()),
    ("Промпт-инжиниринг", ("промпт инжиниринг", "prompt engineering", "дорабатывать промпты"), ()),
    ("Генеративный ИИ", ("генеративного ии", "генеративный ai", "генеративного ai", "generative ai"), ()),
    ("AI-агенты", ("ai агентов", "ai-агентов", "ai agents", "агентные системы", "агентными системами"), ()),
    ("Интеграционное тестирование", (), ()),
)

COMPETENCIES = {
    "fundamentals": {
        "ООП": ("oop", "объектно-ориентированное программирование", "объектно ориентированное программирование",
                "объектно-ориентированного программирования"),
        "Алгоритмы": ("алгоритмы", "алгоритмов", "algorithms"),
        "Структуры данных": ("структуры данных", "структур данных", "структурами данных", "data structures"),
        "Многопоточность": ("многопоточное программирование", "многопоточного программирования",
                           "многопоточность", "многопоточности", "multithreading", "multithreaded programming"),
        "Асинхронное программирование": ("асинхронного программирования", "asynchronous programming"),
        "Шаблоны проектирования": ("шаблонов проектирования", "паттерны проектирования",
                                  "паттернов проектирования", "design patterns"),
        "SOLID": (), "TDD": ("test driven development", "test-driven development"),
        "DDD": ("domain driven design", "domain-driven design"),
        "Микросервисы": ("микросервисная архитектура", "микросервисной архитектуры", "микросервисов",
                         "microservices", "microservice architecture"),
        "Проектирование баз данных": ("проектирования баз данных", "database design"),
        "Оптимизация SQL": ("оптимизация sql-запросов", "оптимизации sql-запросов", "sql optimization"),
        "Распределённые системы": ("распределенные системы", "распределенных систем", "distributed systems"),
    },
    "testing": {
        "Unit testing": ("unit-тесты", "unit-тестов", "unit tests", "unit testing", "юнит-тесты",
                         "модульные тесты", "модульных тестов", "модульное тестирование"),
        "Integration testing": ("integration tests", "интеграционные тесты", "интеграционных тестов",
                                "интеграционное тестирование", "интеграционного тестирования"),
        "E2E testing": ("end-to-end testing", "e2e-тесты", "e2e-тестов", "сквозное тестирование"),
        "Нагрузочное тестирование": ("нагрузочного тестирования", "load testing"),
        "Автоматизация тестирования": ("автоматизации тестирования", "test automation"),
        "Code review": ("code-review", "код-ревью", "ревью кода", "проверка кода"),
        "JUnit": (), "TestNG": (), "Selenium": (), "Cypress": (), "Mocha": (), "NUnit": (),
    },
    "backend_and_data": {
        "Spring": ("spring framework",), "Spring Boot": ("springboot",), "Hibernate": (),
        "ASP.NET Core": ("asp net core",), "ASP.NET": ("asp net",), "T-SQL": ("transact-sql", "transact sql"),
        "Entity Framework": ("entity framework core",),
        "NestJS": ("nest.js", "nest js"), "Express": ("express.js", "expressjs"),
        "Next.js": ("nextjs", "next js"), "Svelte": (), "RxJS": (), "VBA": (),
        "Статистический анализ": ("статистического анализа", "statistical analysis"),
        "Машинное обучение": ("машинного обучения", "machine learning"),
        "Обработка естественного языка": ("обработки естественного языка", "natural language processing", "nlp"),
        "BPMN": (), "UML": (), "OAuth 2.0": ("oauth2", "oauth 2"), "JWT": (),
    },
    "collaboration": {
        "Командная работа": ("работа в команде", "работы в команде", "работать в команде", "teamwork"),
        "Коммуникация": ("коммуникативные навыки", "коммуникационные навыки", "communication skills"),
        "Критическое мышление": ("критического мышления", "critical thinking"),
        "Тайм-менеджмент": ("управление временем", "time management"),
        "Решение проблем": ("решения проблем", "problem solving", "problem-solving"),
        "Kanban": (),
    },
}

COMPETENCIES.update({
    "web_and_security": {
        "HTTP": ("https",), "TCP": (), "UDP": (), "WebSocket": ("websockets", "web socket"),
        "React Hooks": ("react hooks", "хуки react", "react с hooks"),
        "MobX": (), "Effector": (), "Koa": ("koa.js",), "Playwright": (),
        "React Testing Library": ("react test library", "react testing library"),
        "Centrifugo": (), "DOM": (), "Async/await": ("async / await",),
        "Promises": ("промисы", "промисов", "promises", "promise"),
        "Адаптивная вёрстка": ("адаптивная верстка", "адаптивной верстки", "responsive design"),
        "Вёрстка": ("верстка", "верстки", "верстку", "layout development"),
        "Кеширование": ("кэширование", "кеширования", "кэширования", "caching"),
        "ORM": ("object relational mapping", "object-relational mapping"),
        "Реляционные базы данных": ("реляционных баз данных", "реляционными базами данных", "relational databases",
                                     "реляционные субд", "реляционных субд", "реляционными субд"),
        "Индексы БД": ("индексы", "индексов", "database indexes"),
        "Транзакции": ("транзакций", "транзакциями", "transactions"),
        "Key-value databases": ("key-value", "key value", "ключ-значение", "сервис хранения ключепар", "хранилища ключ-значение"),
        "In-memory databases": ("in-memory", "in memory databases"),
        "XSS": (), "CSRF": (), "SQL injection": ("sql-инъекции", "sql injections", "sql-инъекций"),
        "Rate limiting": ("rate-limiting", "ограничение частоты запросов"),
        "Валидация данных": ("валидация", "валидации", "data validation"),
        "Контроль доступа": ("права доступа", "прав доступа", "управление доступом", "access control"),
        "Информационная безопасность": ("информационной безопасности", "обеспечение безопасности", "information security"),
        "OWASP": (), "TLS": (), "SSL": (), "SAML": (), "OpenID Connect": ("oidc",),
    },
    "infrastructure": {
        "VLAN": (), "VPN": (), "802.1X": (), "MCSA": (), "MCSE": (), "LPIC": ("lpic-1", "lpic-2", "lpic-3"),
        "Kaspersky Endpoint Security": ("kaspersky endpoint security для бизнеса",),
        "Samba": ("sambadc", "samba dc"), "FreeIPA": (), "Astra Linux": (), "ALT Linux": (),
        "Kerberos": (), "Yandex Cloud": ("yandex.cloud", "яндекс облако", "яндекс облака"),
        "VictoriaMetrics": ("victoria metrics",), "Azure DevOps": (), "D-Link": ("d-link", "d link"),
        "HP": ("hewlett packard",), "ITSM": (), "InfraManager": ("инфраменеджер",),
        "Сетевые технологии": ("сетевых технологий", "компьютерные сети", "компьютерных сетей", "networking"),
        "Администрирование систем": ("системное администрирование", "системного администрирования", "system administration"),
        "Контейнеризация": ("контейнеризации", "containerization", "контейнерная виртуализация", "контейнерной виртуализации"),
        "Оркестрация контейнеров": ("оркестрации контейнеров", "container orchestration"),
        "Мониторинг": ("мониторинга", "monitoring"), "Логирование": ("логирования", "logging"),
        "Трассировка": ("трассировки", "tracing"),
        "Высокая доступность": ("высокодоступной", "высокодоступных", "high availability"),
        "Автоматизация": ("автоматизировать", "автоматизации", "automation"),
        "Техническая поддержка": ("поддержка пользователей", "поддержки пользователей", "technical support"),
        "Управление инцидентами": ("разбор инцидентов", "разбора инцидентов", "incident management"),
    },
    "data_and_analysis": {
        "PySpark": (), "YARN": (), "Soda DQ": ("soda data quality",),
        "Data Quality": ("качество данных", "качества данных"), "SCD": ("slowly changing dimensions",),
        "Моделирование данных": ("моделирования данных", "data modeling", "data modelling"),
        "Витрины данных": ("витрин данных", "витринами данных", "data marts", "data mart"),
        "Data pipelines": ("пайплайны обработки данных", "пайплайнов обработки данных", "data pipeline"),
        "Airflow DAG": ("dag", "dags", "airflow dags"), "Backfill": ("backfill-стратегии",),
        "Бизнес-анализ": ("бизнес анализ", "бизнес-требований", "бизнес-требования", "business analysis"),
        "Техническая документация": ("технической документации", "разработка документации", "ведения документации",
                                     "ведение документации", "technical documentation"),
        "ETL pipelines": ("etl-пайплайны", "etl-пайплайнов"),
        "Рефакторинг": ("рефакторинга", "refactoring"),
        "E-commerce": ("ecommerce", "e commerce", "электронная коммерция"),
        "Логистика": ("логистики", "logistics"), "SLA": (),
        "Процессы и потоки": ("процессов и потоков", "процессов / потоков", "processes and threads"),
        "Файловые системы": ("файловой системы", "файловых систем", "file systems"),
        "Фоновые задачи": ("фоновых задач", "background tasks"),
        "Управление релизами": ("выпуск релизов", "выпуска релизов", "release management"),
        "Интеграция систем": ("интеграции с внешними", "интеграция с внешними", "system integration"),
    },
    "general_soft_skills": {
        "Ответственность": ("ответственности", "responsibility"),
        "Самостоятельность": ("самостоятельно", "самостоятельности", "independence"),
        "Обучаемость": ("готовность учиться", "быстро обучаться", "learning ability"),
        "Инициативность": ("инициативности", "initiative"),
        "Внимание к деталям": ("внимательность", "attention to detail"),
        "Аналитическое мышление": ("аналитического мышления", "analytical thinking"),
        "Управление командой": ("распределение задач", "контроль задач сотрудников", "team leadership"),
        "Коммуникация с бизнесом": ("взаимодействие с бизнесом", "коммуникация с бизнес-заказчиками",
                                  "общение с заказчиками", "stakeholder communication"),
        "Презентация результатов": ("презентации результатов", "presentation skills"),
        "Работа с обратной связью": ("обратную связь", "feedback"),
    },
})

COMPETENCIES["programming_concepts"] = {
    "Типы данных": ("типов данных", "data types"), "Функции": ("функций", "functions"),
    "Прототипы": ("прототипов", "prototypes"), "Наследование": ("наследования", "inheritance"),
    "Классы": ("классов", "classes"), "Обработка ошибок": ("обработки ошибок", "error handling"),
    "События браузера": ("событий браузера", "browser events"),
    "Сетевые запросы": ("сетевых запросов", "network requests"),
    "Мемоизация": ("мемоизации", "memoization"),
    "Архитектурные паттерны": ("архитектурных паттернов", "architectural patterns"),
    "Жизненный цикл разработки ПО": ("от анализа до выхода в промышленную эксплуатацию", "software development lifecycle", "sdlc"),
    "Оптимизация производительности": ("оптимизации производительности", "performance optimization"),
    "Управление состоянием": ("клиентского состояния", "state management"),
    "Backend development": ("backend-части", "backend-разработка", "backend development", "бэкенд-разработка"),
    "API integration": ("взаимодействия с api", "взаимодействие с api", "api integrations"),
    "API testing": ("тестирование api", "тестирования api", "api tests"),
    "Преобразование данных": ("преобразования данных", "data transformation"),
    "Сетевое оборудование": ("сетевого оборудования", "сетевой инфраструктурой", "network equipment"),
    "L3": (), "Grain": (), "Airflow operators": ("airflow операторы",),
    "Airflow sensors": ("airflow сенсоры",), "Last-mile": ("last mile",), "Cross-border": ("cross border",),
    "Метрики": ("метрик", "metrics"),
    "Импортозамещение": ("отечественные программно-аппаратные решения", "импортозамещения"),
    "Информационные технологии": ("информационных технологий", "information technology"),
    "Организация рабочих мест": ("организации рабочих мест",),
}

_known_names = {name.casefold().replace("ё", "е"): name for group in COMPETENCIES.values() for name in group}
_reviewed_forms = {}
for _name, _aliases, _forms in REVIEWED_COMPETENCIES:
    if _name.casefold() == "интеграция api":
        _name = "API integration"
    if _name.casefold() == "интеграционное тестирование":
        _name = "Integration testing"
    _key = _name.casefold().replace("ё", "е")
    _found = _known_names.get(_key)
    if _found:
        for _group in COMPETENCIES.values():
            if _found in _group:
                _group[_found] = tuple(dict.fromkeys((*_group[_found], *_aliases)))
    else:
        COMPETENCIES.setdefault("engineering_and_tools", {})[_name] = _aliases
        _known_names[_key] = _name
    if _forms:
        _reviewed_forms[_key] = _forms

EXTRA_TOKEN_FORMS = _reviewed_forms
EXTRA_SKILLS = tuple(name for entries in COMPETENCIES.values() for name in entries)
EXTRA_ALIASES = {name.casefold().replace("ё", "е"): tuple(" ".join(alias.casefold().replace("ё", "е").split()) for alias in aliases)
                 for entries in COMPETENCIES.values() for name, aliases in entries.items()}
EXTRA_DISPLAY_NAMES = {name.casefold().replace("ё", "е"): name for name in EXTRA_SKILLS}

# Additional inflections/spellings reviewed against development documents.
# They do not imply related technologies or convert company context to requirements.
EXTRA_ALIASES["react hooks"] += ("react with hooks", "глубокое понимание хуков")
EXTRA_ALIASES["code review"] += ("код ревью", "код ревью коллег",)
EXTRA_ALIASES["командная работа"] += ("командной работы", "совместная работа с разработчиками", "работать в коллективе")
EXTRA_ALIASES["e2e testing"] += ("e2e тестов", "e2e тесты")
EXTRA_ALIASES["коммуникация с бизнесом"] += ("работа с разработчиками и бизнесом",)
EXTRA_ALIASES["реляционные базы данных"] += ("реляционных бд", "реляционными бд")
EXTRA_ALIASES["in-memory databases"] += ("inmemory бд", "inmemory")
EXTRA_ALIASES["администрирование систем"] += ("администрирование серверов",)
EXTRA_ALIASES["astra linux"] += ("astra",)
EXTRA_ALIASES["astra linux"] += ("asrta linux",)
EXTRA_ALIASES["моделирование данных"] += ("моделирование dwh", "моделирования dwh")
EXTRA_ALIASES["техническая документация"] += ("подготовка технических спецификаций", "подготовки технических спецификаций")
EXTRA_ALIASES["soda dq"] += ("soda",)
EXTRA_ALIASES["нагрузочное тестирование"] += ("нагрузочных тестов", "нагрузочные тесты")
EXTRA_ALIASES["управление инцидентами"] += ("разбирать инциденты", "разбор инцидентов с данными")
EXTRA_ALIASES["автоматизация тестирования"] += ("автотесты", "автотестов")
EXTRA_ALIASES["файловые системы"] += ("устройства фс", "фс")
EXTRA_ALIASES["отказоустойчивые системы"] += ("отказоустойчивые сервисы",)
EXTRA_ALIASES["высоконагруженные системы"] += ("высоконагруженные сервисы",)
EXTRA_ALIASES["motion design"] += ("дизайн motion",)
EXTRA_ALIASES["game development"] += ("игровая индустрия", "игровой индустрии", "геймдеве")
EXTRA_ALIASES["3d-печать"] += ("3d-печатью",)
EXTRA_ALIASES["коммуникация"] += ("коммуникабельность", "коммуникабельный", "коммуникативность", "умение общаться")
EXTRA_ALIASES["обучаемость"] += ("быстро учиться", "быстрая обучаемость", "обучаемый", "быстро осваивать", "гибкость в обучении")
EXTRA_ALIASES["аналитическое мышление"] += ("аналитический склад ума",)
EXTRA_ALIASES["жизненный цикл разработки по"] += ("этапы создания программного обеспечения",)
EXTRA_ALIASES["технические чертежи"] += ("архитектурными или инженерными чертежами", "инженерными чертежами")
EXTRA_ALIASES["серверное оборудование"] += ("аппаратной части сервера",)
EXTRA_ALIASES["ответственность"] += ("ответственный",)
EXTRA_ALIASES["самостоятельность"] += ("самостоятельный", "автономность")
EXTRA_ALIASES["инициативность"] += ("инициативный", "проактивность", "проактивный")
EXTRA_ALIASES["статистический анализ"] += ("статистические методы", "статистических методов", "статистика")
EXTRA_ALIASES["многопоточность"] += ("разработка многопоточных приложений", "разработки многопоточных приложений")
EXTRA_ALIASES["javascript"] = EXTRA_ALIASES.get("javascript", ()) + ("ecmascript", "es6", "es2015", "es2016", "es2017", "es2020")

EXPRESSION_RULES_VERSION = "expressions-1.4"
CATALOG_VERSION = 'professional-catalog-1.13'

DEFAULT_SKILLS = ('Python',
 'Java',
 'JavaScript',
 'TypeScript',
 'C++',
 'C#',
 '.NET',
 'SQL',
 'PostgreSQL',
 'MySQL',
 'MongoDB',
 'Neo4j',
 'Linux',
 'Windows Server',
 'Docker',
 'Kubernetes',
 'Git',
 'FastAPI',
 'Django',
 'Flask',
 'React',
 'Angular',
 'Vue',
 'Node.js',
 'REST API',
 'GraphQL',
 'Redis',
 'Kafka',
 'RabbitMQ',
 'AWS',
 'Azure',
 'GCP',
 'Terraform',
 'Ansible',
 'Jenkins',
 'GitLab CI',
 'CI/CD',
 'HTML',
 'CSS',
 'PowerShell',
 'Bash',
 'VMware',
 'VMware ESXi',
 'MS Exchange',
 'Active Directory',
 'TCP/IP',
 'DNS',
 'Pandas',
 'NumPy',
 'scikit-learn',
 'TensorFlow',
 'PyTorch',
 'Excel',
 'Power BI',
 'Tableau',
 'Agile',
 'Scrum',
 '1C',
 'SAP',
 'English',
 'Ukrainian',
 'Russian',
 'Hadoop',
 'Spark',
 'Flink',
 'Doris',
 'Kudu',
 'Iceberg',
 'Airflow',
 'DWH',
 'Data Lake',
 'ETL',
 'ELT',
 'Kotlin',
 'NiFi',
 'ClickHouse',
 'Helm',
 'Prometheus',
 'Grafana',
 'IaC',
 'Golang',
 'PHP',
 'Laravel',
 'Swift',
 'Objective-C',
 'Assembler',
 'Lua',
 'Delphi',
 'Oracle',
 'SQLite',
 'Trino',
 'dbt',
 'Hive',
 'HDFS',
 'Memcached',
 'gRPC',
 'Zabbix',
 'ELK',
 'Nginx',
 'DHCP',
 'LDAP',
 'Jira',
 'Confluence',
 'GitOps',
 'Argo CD',
 'ROS',
 'ROS2',
 'SCADA',
 'АСУ ТП',
 'КИПиА',
 'ПЛК',
 'CoDeSys',
 'TIA Portal',
 'AutoCAD',
 'Revit',
 'Figma',
 'Jest',
 'LLM',
 'RAG',
 'OpenCV',
 'MLflow',
 'HuggingFace',
 'Qdrant',
 'Milvus',
 'FAISS',
 'Ollama',
 'vLLM',
 'OpenPyXL',
 'Computer Vision',
 'Windows',
 'Ubuntu',
 'CentOS',
 'Bootstrap',
 'Postman',
 'Matplotlib',
 'GitHub Actions',
 'aiogram',
 'Tailwind CSS',
 'Sass',
 'jQuery',
 'Elasticsearch',
 'Cisco',
 'Swagger',
 'Proxmox',
 'MikroTik',
 'Pytest',
 'Redux',
 'SQLAlchemy',
 'SCSS',
 'Celery',
 'Vite',
 'Webpack',
 'Django REST Framework',
 'Nuxt')

SKILL_ALIASES = {'english': ('английский', 'английского', 'английским'),
 '1c': ('1с', '1c:предприятие', '1с:предприятие'),
 'golang': ('язык go', 'языка go', 'на go', 'в go', 'go разработчик', 'go разработчиков'),
 'асу тп': ('асутп',),
 'huggingface': ('hugging face',),
 'computer vision': ('компьютерное зрение', 'компьютерного зрения', 'компьютерном зрении'),
 'python': ('python 2', 'python 3', 'python2', 'python3'),
 'javascript': ('js', 'java script'),
 'postgresql': ('postgres',),
 'ms exchange': ('microsoft exchange',),
 'sql': ('ms sql', 'microsoft sql', 'sql server', 'ms sql server', 'microsoft sql server', 'mssql'),
 'ms isa': ('microsoft isa',),
 'fastapi': ('fast api',),
 'rest api': ('rest apis', 'restful api', 'restful apis'),
 'c++': ('cpp', 'c plus plus', 'с++'),
 'c#': ('c sharp', 'csharp', 'c-sharp', 'с#'),
 'node.js': ('nodejs', 'node js'),
 '.net': ('dotnet', 'dot net'),
 'ci/cd': ('ci cd', 'ci-cd'),
 'kubernetes': ('k8s',),
 'active directory': ('active-directory',),
 'windows server': ('windows-server',),
 'scikit-learn': ('scikit learn', 'sklearn'),
 'hadoop': ('apache hadoop',),
 'spark': ('apache spark',),
 'flink': ('apache flink',),
 'doris': ('apache doris',),
 'kudu': ('apache kudu',),
 'iceberg': ('apache iceberg',),
 'airflow': ('apache airflow',),
 'nifi': ('apache nifi',),
 'dwh': ('data warehouse', 'data warehousing'),
 'data lake': ('data-lake',),
 'iac': ('infrastructure as code', 'infrastructure-as-code'),
 'tailwind css': ('tailwind', 'tailwindcss'),
 'github actions': ('github-actions',),
 'elasticsearch': ('elastic search',),
 'proxmox': ('proxmox ve',),
 'mikrotik': ('микротик',),
 'django rest framework': ('drf',),
 'elk': ('elk stack',),
 'llm': ('large language model', 'large language models'),
 'php': ('php 7', 'php 8', 'php7', 'php8'),
 'nuxt': ('nuxt.js', 'nuxtjs', 'nuxt js')}

DISPLAY_NAMES = {
    "python": "Python", "javascript": "JavaScript", "postgresql": "PostgreSQL",
    "ms exchange": "MS Exchange", "sql": "SQL", "ms isa": "MS ISA", "fastapi": "FastAPI",
    "rest api": "REST API", "c++": "C++", "c#": "C#", "node.js": "Node.js", ".net": ".NET",
    "ci/cd": "CI/CD", "kubernetes": "Kubernetes", "active directory": "Active Directory",
    "windows server": "Windows Server", "scikit-learn": "scikit-learn",
    "hadoop": "Hadoop", "spark": "Spark", "flink": "Flink", "doris": "Doris",
    "kudu": "Kudu", "iceberg": "Iceberg", "airflow": "Airflow", "nifi": "NiFi",
    "dwh": "DWH", "data lake": "Data Lake", "iac": "IaC",
}

DEFAULT_SKILLS = tuple(dict.fromkeys((*DEFAULT_SKILLS, *EXTRA_SKILLS)))
for _skill, _aliases in EXTRA_ALIASES.items():
    SKILL_ALIASES[_skill] = tuple(dict.fromkeys((*SKILL_ALIASES.get(_skill, ()), *_aliases)))
SKILL_ALIASES["javascript"] += ("javascript core", "js core")
SKILL_ALIASES[".net"] += (".net core",)
SKILL_ALIASES["llm"] += ("llms", "большие языковые модели", "больших языковых моделях", "больших языковых моделей")
SKILL_ALIASES["оптимизация sql"] += ("оптимизация запросов", "оптимизации запросов")
DISPLAY_NAMES.update(EXTRA_DISPLAY_NAMES)

# Each verb must immediately precede a known target (optionally through one
# listed preposition). Arbitrary intervening words are not consumed.
# Forms are listed explicitly: both aspects (разрабатывал/разработал), past and
# present, infinitive and the cases of the verbal noun (в разработке, настройкой).
ACTIVITY_VERBS = {
    "develop": (
        r"разработ(?:к(?:а|и|е|у|ой|ою)|а(?:л[аи]?|ть|ю|ем|ет|ют))|разрабатыва(?:л[аи]?|ть|ю|ем|ет|ют)|"
        r"созда(?:ва(?:л[аи]?|ть)|л[аи]?|ть|ю|[её]м|[её]т|ют|ни(?:е|я|ю|ем|и))|"
        r"develop(?:s|ed|ing|ment)?|build(?:s|ing)?|built|creat(?:e|es|ed|ing)"
    ),
    "administer": (
        r"администрировани(?:е|я|ю|ем|и)|администрирова(?:л[аи]?|ть)|администриру(?:ю|ем|ет|ют)|"
        r"administer(?:s|ed|ing)?|administration"
    ),
    "deploy": (
        r"разв[её]ртывани(?:е|я|ю|ем|и)|разв[её]ртыва(?:л[аи]?|ть|ю|ем|ет|ют)|"
        r"разворачива(?:л[аи]?|ть|ю|ем|ет|ют)|разверн(?:ул[аи]?|уть|у|[её]м|[её]т|ут)|"
        r"deploy(?:s|ed|ing|ment|ments)?"
    ),
    "configure": (
        r"настройк(?:а|и|е|у|ой|ою)|настраива(?:л[аи]?|ть|ю|ем|ет|ют)|настро(?:ил[аи]?|ить|ю|им|ит|ят)|"
        r"configur(?:e|es|ed|ing|ation)"
    ),
    "test": (
        r"тестировани(?:е|я|ю|ем|и)|(?:про)?тестирова(?:л[аи]?|ть)|(?:про)?тестиру(?:ю|ем|ет|ют)|"
        r"test(?:s|ed|ing)?"
    ),
}

def extraction_code_hashes():
    root = Path(__file__).resolve().parents[1]
    return {
        name: hashlib.sha256((root / name).read_bytes()).hexdigest()
        for name in (
            "scorer/dictionary.py",
            "scorer/preprocessing.py",
            "Parser/vacancy_requirements.py",
            "Parser/vacancy_parser.py",
            "Parser/vacancy_context.py",
            "Parser/vacancy_discovery.py",
            "Parser/vacancy_phrases.py",
        )
    }


def require_extraction_quality(report, *, backend="expanded_regex", minimum=0.6):
    if report.get("split") != "holdout" or report.get("catalog_version") != CATALOG_VERSION:
        raise ValueError("Нужен контрольный отчёт для текущей версии каталога, а не development.")
    hashes = report.get("code_sha256", {})
    if any(hashes.get(name) != digest for name, digest in extraction_code_hashes().items()):
        raise ValueError("После контрольной проверки код изменился — нужен новый контрольный отчёт.")
    variant = report.get("variants", {}).get(backend, {})
    if not variant.get("holdout_target_confirmed") or not variant.get("precision_not_lower_than_baseline"):
        raise ValueError("Качество извлечения на независимой выборке ещё не подтверждено.")
    for key in ("micro_detection", "micro_requirements"):
        recall = variant.get(key, {}).get("recall")
        if not isinstance(recall, (float, int)) or isinstance(recall, bool) or recall < minimum or recall > 1:
            raise ValueError("Recall извлечения должен быть не ниже 0,6.")
    return {
        "catalog_version": CATALOG_VERSION,
        "backend": backend,
        "extraction_dataset_sha256": report.get("dataset_sha256"),
    }
