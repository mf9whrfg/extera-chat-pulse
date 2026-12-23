# Chat Pulse (Пульс чата)

[![CI](https://github.com/mf9whrfg/extera-chat-pulse/actions/workflows/ci.yml/badge.svg)](https://github.com/mf9whrfg/extera-chat-pulse/actions/workflows/ci.yml)
![exteraGram](https://img.shields.io/badge/exteraGram-%3E%3D12.5.1-2AABEE)
![SDK](https://img.shields.io/badge/Plugins%20SDK-%3E%3D1.4.5.0-FF8A00)
![License](https://img.shields.io/badge/license-MIT-green)

Минималистичная нативная «пилюля» для **exteraGram**, показывающая прямо в шапке чата и в профиле:
- **серию дней общения подряд** (текущую + рекорд + индикатор риска потери серии);
- **мини-график активности за 7 дней** из нативных Android View (адаптация под любую светлую/тёмную тему);
- **среднее время ответа** (отдельно ваше и собеседника, с фильтром длинных ночных пауз);
- **интерактивный BottomSheet** по нажатию: переключение 7 / 14 дней, тап по столбцу с деталями за день, 24-часовая тепловая полоса и пиковый час, синхронизация истории и сброс;
- **топ чатов по сериям (Leaderboard)** в настройках плагина.

**100% локально:** все метрики считаются на устройстве и хранятся в JSON отдельно для каждого аккаунта (`chat_pulse_data/stats_acc_<n>.json`). Никаких сторонних серверов и PIP-зависимостей.

<p align="center">
  <img src="docs/preview.svg" alt="Chat Pulse Preview" width="840" />
</p>

## Установка

1. Скачайте файл [`chat_pulse.plugin`](chat_pulse.plugin) из этого репозитория.
2. Отправьте его в «Избранное» (или откройте напрямую) в **exteraGram 12.5.1+** (SDK **1.4.5.0+**).
3. Нажмите на файл → **Установить плагин** и включите **Chat Pulse**.

## Возможности

| Функция | Описание |
| --- | --- |
| **Нативная пилюля** | В шапке чата и/или в профиле, автоматически подстраивается под цвета темы |
| **3 стиля пилюли** | Полный (серия + 7-дн. график + ответ), Серия + график, Компактный |
| **Гибкое позиционирование** | Слева / По центру / Справа + настройка вертикального отступа в dp, автоучёт закреплённого бара |
| **Умный подсчёт серии** | Режим «Любое сообщение» или «Только взаимные дни», сохранение серии до конца текущего дня (`at risk`) |
| **Среднее время ответа** | Вычисляет только реальные смены хода (отсечка пауз: 6 / 12 / 24 / 48 ч) |
| **Авто-сканирование** | При первом открытии диалога разово подгружает недавнюю историю через `TL_messages_getHistory` (100 / 250 / 500 сообщ.) |
| **Мультиаккаунт** | Изолированное хранилище и `NotificationCenter`-наблюдатели для каждого аккаунта |
| **RU / EN локализация** | Автоматически подстраивается под язык Telegram, можно переключить вручную |
| **Пункты меню** | «Пульс чата» в меню действий чата и профиля (долгое нажатие запускает синхронизацию истории) |
| **Экспорт** | Выгрузка JSON в папку плагина + копирование краткого рейтинга в буфер обмена |

## Уровни серии

- `• 0` — нет активной серии
- `• 1–2` — начало (`spark`)
- `🔥 3–6` — разгон (`warm`)
- `🔥 7–29` — огонь (`hot`)
- `🔥 30–99` — инферно (`inferno`)
- `👑 100+` — легенда (`legend`)

## Разработка и тесты

Локальный движок аналитики полностью изолирован от Android SDK и покрыт unit-тестами:

```bash
python3 -m py_compile chat_pulse.plugin
python3 -m unittest discover -s tests -v
```

Структура репозитория:

```text
extera-chat-pulse/
├── .github/workflows/ci.yml   # Проверки Python 3.11 (compile + unittest)
├── docs/preview.svg           # Визуальное превью для README
├── tests/test_chat_pulse.py   # Тесты метаданных, стриков, времени ответа и хранилища
├── chat_pulse.plugin          # Готовый однофайловый плагин для exteraGram
├── LICENSE
└── README.md
```

## English Summary

**Chat Pulse** is a single-file Python plugin for **exteraGram** (`>=12.5.1`, Plugins SDK `>=1.4.5.0`) that adds a subtle, theme-aware native pill to your chat header and profile screen showing:
- current & best daily streak (with at-risk reminder and tier colors),
- a crisp native 7-day activity mini bar chart,
- average reply time (yours vs theirs, filtering long idle gaps),
- a tap-to-open interactive BottomSheet with 7/14-day stacked bars, 24-hour activity heat strip, peak hour, history sync via `TL_messages_getHistory`, and a cross-chat streak leaderboard.

All analytics run **100% locally** per account with zero external requests and zero pip dependencies.

## Лицензия

[MIT](LICENSE)
