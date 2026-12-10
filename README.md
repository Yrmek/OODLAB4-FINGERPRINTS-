# Biometric Fingerprint Verification (Arduino/UART + OpenCV SIFT + Siamese NN)

Полный end-to-end пайплайн биометрической верификации по отпечаткам пальцев на Python: от аппаратного захвата изображений с оптического сенсора через **Arduino / UART** до предобработки, извлечения ключевых точек **SIFT** и обучения **сиамской нейросети** (`TensorFlow / Keras`) с функцией потерь `Contrastive Loss`.

## Архитектура пайплайна

```mermaid
flowchart LR
    HW[Оптический сканер<br/>+ Arduino UART] -->|pyserial 57600 baud<br/>пакеты 0xEF 0x01| CAP[hardware_capture/<br/>распаковка 4-bit → 8-bit PNG]
    CAP --> PRE[RESIZE.py<br/>Центрированный кроп 160×160]
    PRE --> FEAT[OpenCV: Resize 128×128<br/>+ CLAHE + SIFT дескрипторы]
    FEAT --> AUG[Albumentations<br/>SiameseDataGenerator]
    AUG --> NN[Siamese Network<br/>TensorFlow/Keras + Contrastive Loss]
    NN --> VER[Попарная верификация<br/>distance vs threshold]
```

## Основные компоненты

1. **Аппаратный сбор собственного датасета (`hardware_capture/`)**
   - `collect_fingerpr.py` и `image_scanner.py`: чтение сырых байтов с оптического сканера отпечатков пальцев через последовательный порт (`pyserial`, 57600 бод).
   - Разбор бинарных пакетов протокола сенсора (маркер `0xEF 0x01`, длина полезной нагрузки, контрольная сумма) и распаковка 4-битных пикселей (2 пикселя в байте) в 8-битные grayscale PNG размером `256×288`.
   - Автоматическая раскладка снимков по директориям классов (`finger_1`, `finger_2`, …).

2. **Предобработка изображений (`RESIZE.py`, `sample.ipynb`)**
   - Центрированное кадрирование отпечатков до `160×160` (`RESIZE.py`).
   - Адаптивное выравнивание гистограммы (**CLAHE**) для усиления контраста папиллярного рисунка.
   - Извлечение ключевых точек и 128-мерных дескрипторов **SIFT** (`cv2.SIFT_create`, до 100 точек + нормализованные координаты `(x, y)` → тензор `(100, 130)`).

3. **Сиамская нейросеть (`sample.ipynb`)**
   - Кастомный генератор положительных и отрицательных пар `SiameseDataGenerator` с аугментацией (`Albumentations`) и разделением на train/val.
   - Обучение сиамской модели в **TensorFlow / Keras** (`RMSprop`, `Contrastive Loss`, кастомные метрики `distance_accuracy`, `pos_dist`, `neg_dist`, сохранение лучших весов через `ModelCheckpoint`).
   - Функция инференса `compare_fingerprints(img1, img2, threshold)` для попарной верификации отпечатков.

## Структура проекта

```text
.
├── hardware_capture/
│   ├── collect_fingerpr.py  # Парсер бинарных пакетов сканера (Arduino/UART → PNG)
│   └── image_scanner.py     # Пакетный сбор датасета отпечатков по классам
├── RESIZE.py                # Центрированный кроп сканов 256×288 → 160×160
├── sample.ipynb             # CLAHE + SIFT + Siamese NN (обучение и верификация)
├── requirements.txt         # Зависимости Python
└── .gitignore               # Исключение тяжёлых весов и виртуальных окружений
```

## Стек технологий

`Python` · `TensorFlow / Keras` · `OpenCV (CLAHE, SIFT)` · `Albumentations` · `scikit-learn` · `NumPy` · `Pillow` · `pyserial` · `matplotlib`

## Запуск

```bash
git clone https://github.com/Yrmek/OODLAB4-FINGERPRINTS-.git
cd OODLAB4-FINGERPRINTS-
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

- Для сбора собственных сканов подключите Arduino со сканером и укажите порт в `hardware_capture/image_scanner.py` (`SERIAL_PORT = '/dev/ttyUSB0'`).
- Для обучения и проверки сиамской сети откройте `sample.ipynb` в Jupyter Notebook.
