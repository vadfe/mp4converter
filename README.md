# Video Converter

Конвертер видео для сжатия файлов с использованием CV2 + FFmpeg.

## Установка

1. Установите FFmpeg (обязательно):
   - Windows: `choco install ffmpeg` или скачайте с [ffmpeg.org](https://ffmpeg.org/download.html)
   - Linux: `sudo apt install ffmpeg`
   - macOS: `brew install ffmpeg`

2. Установите Python зависимости:
```bash
pip install -r requirements.txt
```

## Использование

### Тестовый режим (один файл)
```bash
python main.py video.mp4
```

### Продакшен режим (все файлы)
```bash
python main.py
```

## Структура проекта

- `input/` - Поместите сюда исходные видео
- `output/` - Сюда сохраняются сжатые файлы
- `temp/` - Временные файлы (автоочистка)

## Параметры конвертации

- Разрешение: 720p (1280x720)
- Видео кодек: H.264
- Битрейт: ~2.5 Mbps
- Аудио: AAC 128k

Целевой размер: ~25-30 МБ для видео 3-4 минуты
