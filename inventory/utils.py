import qrcode
from io import BytesIO
from django.core.files import File
from PIL import Image, ImageDraw, ImageFont
import os


def generate_qr_code(equipment):
    """Генерирует QR-код для оборудования"""
    # Данные для QR-кода
    qr_data = f"INV:{equipment.inventory_number}\n"
    qr_data += f"NAME:{equipment.name}\n"
    qr_data += f"SN:{equipment.serial_number}\n"
    qr_data += f"URL:http://127.0.0.1:8000/equipment/{equipment.pk}/"

    # Создаем QR-код
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=4,
    )
    qr.add_data(qr_data)
    qr.make(fit=True)

    # Создаем изображение
    img = qr.make_image(fill_color="black", back_color="white")

    # Сохраняем во временный буфер
    buffer = BytesIO()
    img.save(buffer, format='PNG')

    # Сохраняем в поле модели
    filename = f'qr_{equipment.inventory_number}.png'
    equipment.qr_code.save(filename, File(buffer), save=False)

    return True