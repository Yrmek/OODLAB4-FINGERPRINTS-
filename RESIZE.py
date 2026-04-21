import cv2
import os
from glob import glob


def process_fingerprint_simple(image_path, output_path, target_size=(160, 160)):
    # 1. Загрузка изображения в градациях серого
    img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
    if img is None:
        print(f"Ошибка загрузки: {image_path}")
        return

    # Получение размеров исходного изображения (высота 288, ширина 256)
    h, w = img.shape
    target_w, target_h = target_size

    # Защита от ошибок, если вдруг попадется файл меньшего размера
    if h < target_h or w < target_w:
        print(f"Ошибка: Изображение {image_path} меньше целевого размера 160x160!")
        return

    # 2. Вычисление геометрического центра кадра
    cX = w // 2
    cY = h // 2

    # 3. Расчет координат для строгого вырезания (по 80 пикселей во все стороны от центра)
    startX = cX - (target_w // 2)
    endX = cX + (target_w // 2)
    startY = cY - (target_h // 2)
    endY = cY + (target_h // 2)

    # 4. Обрезка массива (Crop)
    cropped = img[startY:endY, startX:endX]

    # 5. Сохранение результата
    cv2.imwrite(output_path, cropped)
    print(f"Обработано: {os.path.basename(image_path)} -> Сохранено (Центральный срез {target_w}x{target_h})")


# ==========================================
# Исполняемая часть скрипта
# ==========================================
if __name__ == "__main__":
    input_folder = "my_fingerprints_raw"
    output_folder = "my_fingerprints_160x160"

    # Создание директории, если она отсутствует
    if not os.path.exists(output_folder):
        os.makedirs(output_folder)

    images = glob(os.path.join(input_folder, "*.[jp][pn]g"))

    if not images:
        print(f"В директории '{input_folder}' не найдено изображений.")
    else:
        print(f"Найдено изображений: {len(images)}. Начинаю обрезку...")
        for img_path in images:
            filename = os.path.basename(img_path)
            out_path = os.path.join(output_folder, filename)
            process_fingerprint_simple(img_path, out_path)
        print("Операция успешно завершена.")