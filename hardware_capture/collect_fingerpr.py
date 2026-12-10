import serial
import time
import sys
import os
from datetime import datetime
from PIL import Image

# --- КОНФИГУРАЦИЯ ---
SERIAL_PORT = '/dev/ttyUSB0'  # Замените на порт вашей Arduino
BAUD_RATE = 57600  # Должно совпадать с Serial.begin(57600) в Arduino
IMAGE_WIDTH = 256  # Стандартная ширина сканера
IMAGE_HEIGHT = 288  # Стандартная высота сканера




def parse_and_save_image(raw_data: bytearray, filepath_out: str):
    """
    Разбор пакетов данных сенсора и конвертация в PNG.
    """
    pixels = bytearray()
    i = 0

    # Парсинг пакетов (маркер начала пакета 0xEF 0x01)
    while i < len(raw_data) - 9:
        if raw_data[i] == 0xEF and raw_data[i + 1] == 0x01:
            # Длина пакета (2 байта) начиная с 7-го индекса
            length = (raw_data[i + 7] << 8) | raw_data[i + 8]
            payload_len = length - 2  # Вычитаем 2 байта контрольной суммы

            if i + 9 + payload_len <= len(raw_data):
                payload = raw_data[i + 9: i + 9 + payload_len]

                # Распаковка 4-битных пикселей в 8-битные (2 пикселя в 1 байте)
                for b in payload:
                    high_nibble = (b & 0xF0) >> 4
                    low_nibble = (b & 0x0F)

                    # Умножаем на 17 (0x11), чтобы растянуть диапазон 0-15 в 0-255
                    pixels.append(high_nibble * 17)
                    pixels.append(low_nibble * 17)

            i += (9 + length)  # Переход к следующему пакету
        else:
            i += 1

    if not pixels:
        print("[-] Не удалось найти корректные пакеты с пикселями в потоке.")
        return

    expected_pixels = IMAGE_WIDTH * IMAGE_HEIGHT

    # Нормализация размера массива пикселей под матрицу
    if len(pixels) < expected_pixels:
        print(f"[*] Внимание: получено {len(pixels)} пикселей из {expected_pixels}. Дополняю пустыми.")
        pixels.extend([0] * (expected_pixels - len(pixels)))
    elif len(pixels) > expected_pixels:
        pixels = pixels[:expected_pixels]

    try:
        # Создание изображения в градациях серого ('L')
        img = Image.frombytes('L', (IMAGE_WIDTH, IMAGE_HEIGHT), bytes(pixels))
        img.save(filepath_out)
        print(f"[+] Изображение успешно декодировано и сохранено: {filepath_out}")
    except Exception as e:
        print(f"[-] Ошибка при сохранении картинки: {e}")


def wait_for_image(ser: serial.Serial, filename: str, output_dir: str):
    """
    Ожидание передачи дампа изображения от Arduino.
    """
    img_buffer = bytearray()
    receiving = False

    while True:
        if not receiving:
            # Чтение строки с таймаутом
            line = ser.readline().decode('utf-8', errors='ignore').strip()
            if line == "START_IMG":
                print("\n[+] Начало приема бинарных данных...")
                receiving = True
            elif line == "SUCCESS_STORED":
                print("[+] Модель отпечатка успешно сохранена во flash-памяти сенсора!")
                return
            elif line:
                print(f"Arduino: {line}")
        else:
            # Чтение бинарного потока блоками
            if ser.in_waiting > 0:
                chunk = ser.read(ser.in_waiting)
                img_buffer.extend(chunk)

                # Поиск маркера завершения передачи
                end_marker = b"END_IMG"
                marker_idx = img_buffer.find(end_marker)

                if marker_idx != -1:
                    # Удаление маркера из конца полезных данных
                    img_buffer = img_buffer[:marker_idx]
                    print(f"[+] Прием завершен. Размер сырых данных: {len(img_buffer)} байт.")

                    # Формирование полного пути
                    filepath_out = os.path.join(output_dir, filename)

                    # Декодирование дампа в изображение
                    parse_and_save_image(img_buffer, filepath_out)
                    return
            else:
                # Микро-задержка для снижения нагрузки на CPU
                time.sleep(0.01)


def main():
    # Создание уникальной директории для текущей сессии запуска скрипта
    session_dir = datetime.now().strftime("session_%Y-%m-%d_%H-%M-%S")
    try:
        os.makedirs(session_dir, exist_ok=True)
        print(f"[*] Директория для сохранения изображений создана: {session_dir}")
    except Exception as e:
        print(f"[-] Ошибка при создании директории: {e}")
        sys.exit(1)

    # Инициализация Serial-соединения
    try:
        ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
        print(f"[*] Подключено к {SERIAL_PORT} на скорости {BAUD_RATE} бод")
    except Exception as e:
        print(f"[-] Ошибка инициализации порта: {e}")
        sys.exit(1)

    time.sleep(2)  # Задержка для инициализации перезагрузки Arduino
    ser.reset_input_buffer()

    # Кратковременное ожидание сообщения об успешной инициализации от Arduino
    print("[*] Ожидание ответа от сенсора...")
    start_time = time.time()
    while time.time() - start_time < 3:  # Ждем максимум 3 секунды
        line = ser.readline().decode('utf-8', errors='ignore').strip()
        if line == "FOUND":
            print("[+] Оптический сенсор успешно инициализирован.")
            break

    scan_counter = 1  # Автоматический счетчик для имен файлов и ID

    try:
        while True:
            # Ожидание нажатия Enter
            input(f"\n>>> Нажмите ENTER, чтобы начать сканирование #{scan_counter} (или Ctrl+C для выхода)...")

            ser.reset_input_buffer()  # Очищаем буфер от возможных старых сообщений

            # Отправляем ID (счетчик) в Arduino для старта процесса.
            # Arduino всё ещё ожидает число для запуска, поэтому мы отправляем счетчик.
            ser.write((str(scan_counter) + '\n').encode())
            print(f"[*] Ожидание... Приложите палец к сенсору.")

            # Формируем простое имя файла, например scan_1.png
            filename_png = f"scan_{scan_counter}.png"

            # Передаем управление функции приема
            wait_for_image(ser, filename_png, session_dir)

            scan_counter += 1  # Увеличиваем счетчик для следующего скана

    except KeyboardInterrupt:
        print("\n[*] Завершение работы. Закрытие порта.")
        ser.close()
        sys.exit(0)


if __name__ == '__main__':
    main()