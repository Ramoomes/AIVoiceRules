# AI Voice Rules

Русскоязычная дикторская подготовка для серии по лору Path of Exile 2: проверка сценария, ударений, звуков и стабильности голоса.

Начните с [START_HERE](START_HERE.md). Основные требования к выпуску — [AI Voice Rules](AI_VOICE_RULES.md). Это отдельный репозиторий инструкций, не включение речевых правил в другие проекты.

- [Каталог Skills](skills/README.md): RUAccent, Silero Stress, RuTranscript.
- [Словарь произношений](pronunciation.tsv): контекстные формы и статусы.
- [Методика Sound/Astra и тест](skills/ruaccent/references/voice-workflow.md).
- [Настройки генерации](generation-settings.md).
- [Структура выпусков](episodes/README.md).
- [Проверки версии 1.0](diagnostics/v1.md).

Локальные проверки без сторонних зависимостей:
```bash
python tests/check_repository.py
python tests/test_voice_marks.py
```

Инструкции и конвертер не устанавливают речевые библиотеки и не синтезируют звук. Живые прогоны инструментов и тест Sound проводятся отдельно.
