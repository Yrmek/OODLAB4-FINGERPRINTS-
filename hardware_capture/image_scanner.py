import serial
import time




import cv2
import numpy as np
from pathlib import Path




# ================= НАСТРОЙКИ =================

SERIAL_PORT = '/dev/ttyUSB0'
BAUDRATE = 57600  # Ваша скорость из Serial.begin(57600);


N_IMAGES = 20  # Сколько снимков собрать для одного пальца
BASE_DIR = Path('fingerprint_dataset')


# =============================================

def get_next_finger_dir(base_path: Path) -> Path:
    """Создает новую директорию для следующего пальца."""
    base_path.mkdir(parents=True, exist_ok=True)
    existing_dirs = [d for d in base_path.iterdir() if d.is_dir() and d.name.startswith('finger_')]
    max_id = 0
    for d in existing_dirs:
        try:
            num = int(d.name.split('_')[1])
            if num > max_id:
                max_id = num
        except ValueError:
            continue
    next_dir = base_path / f'finger_{max_id + 1}'
    next_dir.mkdir()
    return next_dir


def decode_zfm_image(blob: bytes) -> np.ndarray:
    """Парсит 'сырой' поток от Arduino, вырезает заголовки и собирает картинку."""
    pixels = bytearray()
    idx = 0

    # Извлекаем payload (полезную нагрузку) из пакетов данных (0x02 или 0x08)
    while idx < len(blob) - 9:
        if blob[idx] == 0xEF and blob[idx + 1] == 0x01:
            pid = blob[idx + 6]
            if pid in (0x02, 0x08):
                length = (blob[idx + 7] << 8) | blob[idx + 8]
                payload_len = length - 2
                if idx + 9 + payload_len <= len(blob):
                    pixels.extend(blob[idx + 9: idx + 9 + payload_len])

                    idx += 9 + length  # Прыгаем к следующему пакету
                    continue
        idx += 1

    if not pixels:
        raise ValueError("В бинарном потоке не найдены пакеты с изображением.")

    # Сканер передает по 2 пикселя в одном байте (4 бита на пиксель). Разворачиваем в 8-бит.
    expanded = bytearray()
    for b in pixels:
        expanded.append(b & 0xF0)  # Левый пиксель
        expanded.append((b & 0x0F) << 4)  # Правый пиксель

    img_array = np.array(expanded, dtype=np.uint8)

    # Подгоняем матрицу под ширину 256 (стандарт R307S)
    remainder = len(img_array) % 256
    if remainder != 0:
        img_array = img_array[:-remainder]  # Обрезаем мусор в конце, если был сбой

    img_matrix = img_array.reshape(-1, 256)
    return img_matrix


def main():
    print(f"[*] Подключение к порту {SERIAL_PORT} на {BAUDRATE} бод...")
    try:
        ser = serial.Serial(SERIAL_PORT, BAUDRATE, timeout=1)
        time.sleep(2)  # Пауза на перезагрузку платы
        ser.reset_input_buffer()
    except Exception as e:
        print(f"[!] Ошибка порта: {e}")
        return

    finger_dir = get_next_finger_dir(BASE_DIR)
    print(f"\n[*] Директория для сохранения текущего сеанса: {finger_dir}")

    for i in range(1, N_IMAGES + 1):
        print(f"\n--- Итерация {i}/{N_IMAGES} ---")

        # 1. Ожидаем флага от Ардуино
        ready = False
        while not ready:
            if ser.in_waiting:
                line = ser.readline().decode('utf-8', errors='ignore').strip()
                if "READY_TO_ENROLL" in line:
                    ready = True

        print(">>> Положите палец на сканер и нажмите Enter...")
        input()

        # 2. Даем команду Ардуине (отправляем ID)
        ser.write(f"{i}\n".encode())
        print("[*] Считывание...")

        # 3. Ловим маркер начала
        started = False
        while not started:
            if ser.in_waiting:
                line = ser.readline().decode('utf-8', errors='ignore').strip()
                if "START_IMG" in line:
                    started = True

        print("[*] Скачивание изображения (около 10-15 сек). Ждите...")

        # 4. Собираем бинарный фарш до флага END_IMG
        blob = bytearray()
        end_marker = b"END_IMG"
        while True:
            if ser.in_waiting:
                chunk = ser.read(ser.in_waiting)
                blob.extend(chunk)
                if end_marker in blob:
                    break

        # Отрезаем сам маркер END_IMG из массива
        blob = blob.split(end_marker)[0]

        # 5. Декодируем и сохраняем
        try:
            img_matrix = decode_zfm_image(blob)
            filepath = finger_dir / f"scan_{i}.png"
            cv2.imwrite(str(filepath), img_matrix)
            print(f"[+] Успех! Сохранено: {filepath}")
        except Exception as e:
            print(f"[!] Ошибка: {e}")
            print("    Буфер SoftwareSerial мог переполниться. Попробуйте снять этот кадр еще раз.")

    ser.close()
    print(f"\n[*] Сбор завершен! Все данные лежат в {finger_dir}")


if __name__ == '__main__':
    main()