import os
import sys
import struct
import subprocess
import marshal
import dis
import io
import urllib.request

PYINSTXTRACTOR_URL = "https://raw.githubusercontent.com/extremecoders-re/pyinstxtractor/master/pyinstxtractor.py"

# Таблица магий заголовка .pyc (первые 2 байта) -> версия Python
PYC_MAGICS = {
    b"\x03\xf3": "2.7",
    b"\x0c\x9e": "3.3",
    b"\x0d\x3e": "3.4",
    b"\x0d\x16": "3.5",
    b"\x0d\x33": "3.6",
    b"\x0d\x42": "3.7",
    b"\x0d\x55": "3.8",
    b"\x0d\x61": "3.9",
    b"\x0d\x6f": "3.10",
    b"\x0d\xa7": "3.11",
    b"\x0d\xcb": "3.12",
    b"\x0d\xf3": "3.13",
}


def _load_code(pyc_path):
    """Читает .pyc и возвращает (code object, версия). Пробует разные смещения заголовка."""
    with open(pyc_path, "rb") as f:
        data = f.read()

    if len(data) < 8:
        raise ValueError("Файл слишком мал, это не .pyc?")

    ver = PYC_MAGICS.get(data[:2], "?")
    # Смещения, с которых обычно начинается marshal-тело:
    #   16 - Py3.7+ (magic+flags+mtime+size), 12 - PyInstaller-специфика,
    #   8  - Py2.7-3.6 (magic+mtime), 4 - pyc без mtime, 0 - сырой marshal
    for offset in (16, 12, 8, 4, 0):
        try:
            return marshal.loads(data[offset:]), ver
        except Exception:
            continue

    raise ValueError(f"Не удалось прочитать marshal из {pyc_path} (magic={data[:4].hex()})")


def dump_bytecode(pyc_path, out_file):
    code_obj, ver = _load_code(pyc_path)

    cur_ver = f"{sys.version_info.major}.{sys.version_info.minor}"
    out_file.write(f"#_Версия_pyc:_{ver}_|_{sys.version}_\n")
    if ver != "?" and ver != cur_ver:
        out_file.write(
            f"#_ВНИМАНИЕ:_байт-код_распечатан_интерпретатором_{cur_ver},_"
            f"а_файл_создан_{ver}_-_дезассемблир_может_быть_некорректным.\n"
        )
    out_file.write("\n")

    out_file.write("#_Переменные_\n")
    out_file.write(repr(code_obj.co_consts) + "\n\n")
    out_file.write("#_Байт-код_\n")

    buf = io.StringIO()
    try:
        dis.dis(code_obj, file=buf)
    except Exception as e:
        buf.write(f"[dis.dis не смог разобрать код этой версии: {e}]\n")
        buf.write(repr(code_obj) + "\n")
    out_file.write(buf.getvalue())


def extract_and_decompile(exe_path):
    if not os.path.exists(exe_path):
        print("Файл не найден.")
        input("Нажмите Enter для выхода...")
        return

    base_dir = os.path.dirname(os.path.abspath(sys.argv[0]))
    extractor = os.path.join(base_dir, "pyinstxtractor.py")
    pycdc = os.path.join(base_dir, "pycdc.exe")
    extracted_dir = exe_path + "_extracted"

    if not os.path.exists(extracted_dir):
        if not os.path.exists(extractor):
            print("Скачиваю pyinstxtractor.py...")
            try:
                urllib.request.urlretrieve(PYINSTXTRACTOR_URL, extractor)
            except Exception as e:
                print(f"Не удалось скачать pyinstxtractor.py: {e}")
                input("Нажмите Enter для выхода...")
                return

        print("Распаковка exe...")
        subprocess.run([sys.executable, extractor, exe_path])

    if not os.path.exists(extracted_dir):
        print("Не удалось распаковать файл.")
        input("Нажмите Enter для выхода...")
        return

    exe_name = os.path.splitext(os.path.basename(exe_path))[0]
    target_pyc = os.path.join(extracted_dir, exe_name + ".pyc")

    if not os.path.exists(target_pyc):
        # если имя main-скрипта отличается - ищем любой .pyc в корне extracted
        candidates = [f for f in os.listdir(extracted_dir) if f.endswith(".pyc")]
        if candidates:
            target_pyc = os.path.join(extracted_dir, candidates[0])
            print(f"Ищу байт-код в {os.path.basename(target_pyc)}")
        else:
            print(f"Файл {exe_name}.pyc не найден в {extracted_dir}")
            input("Нажмите Enter для выхода...")
            return

    output_py = os.path.join(base_dir, exe_name + "_restored.txt")

    if os.path.exists(pycdc):
        print("Декомпиляция через pycdc.exe...")
        with open(output_py, "w", encoding="utf-8") as out_file:
            res = subprocess.run([pycdc, target_pyc], stdout=out_file,
                                 stderr=subprocess.PIPE, text=True)

        if res.returncode == 0 and os.path.getsize(output_py) > 0:
            print(f"Готово. Код сохранен в {output_py}")
            input("Нажмите Enter для выхода...")
            return
        else:
            print("pycdc выдал ошибку, переключаюсь на модуль dis...")

    print("Выгрузка байт-кода через dis...")
    try:
        with open(output_py, "w", encoding="utf-8") as out_file:
            dump_bytecode(target_pyc, out_file)
        print(f"Готово. Байт-код и константы сохранены в {output_py}")
    except Exception as e:
        print(f"Ошибка при выгрузке байт-кода: {e}")

    input("Нажмите Enter для выхода...")


if __name__ == "__main__":
    path = input("Перетащите exe файл сюда или введите путь: ").strip('"')
    extract_and_decompile(path)
