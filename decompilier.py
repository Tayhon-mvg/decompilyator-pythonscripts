import os
import sys
import subprocess
import marshal
import dis
import io
import urllib.request

PYINSTXTRACTOR_URL = "https://githubusercontent.com"

def dump_bytecode(pyc_path, out_file):
    with open(pyc_path, "rb") as f:
        f.seek(16)
        code_obj = marshal.load(f)

    out_file.write("#_Переменные_\n")
    out_file.write(repr(code_obj.co_consts) + "\n\n")
    out_file.write("#_Байт-код_\n")

    buf = io.StringIO()
    dis.dis(code_obj, file=buf)
    out_file.write(buf.getvalue())

def extract_and_decompile(exe_path):
    if not os.path.exists(exe_path):
        print("Файл не найден.")
        return

    base_dir = os.path.dirname(os.path.abspath(__file__))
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
                return

        print("Распаковка exe...")
        subprocess.run([sys.executable, extractor, exe_path])

    if not os.path.exists(extracted_dir):
        print("Не удалось распаковать файл.")
        return

    exe_name = os.path.splitext(os.path.basename(exe_path))[0]
    target_pyc = os.path.join(extracted_dir, exe_name + ".pyc")

    if not os.path.exists(target_pyc):
        print(f"Файл {exe_name}.pyc не найден в {extracted_dir}")
        return

    output_py = os.path.join(base_dir, exe_name + "_restored.txt")

    if os.path.exists(pycdc):
        print("Декомпиляция через pycdc.exe...")
        with open(output_py, "w", encoding="utf-8") as out_file:
            res = subprocess.run([pycdc, target_pyc], stdout=out_file, stderr=subprocess.PIPE, text=True)
        
        if res.returncode == 0 and os.path.getsize(output_py) > 0:
            print(f"Готово. Код сохранен в {output_py}")
            return
        else:
            print("pycdc выдал ошибку, переключаюсь на модуль dis...")

    print("Выгрузка байт-кода через dis...")
    with open(output_py, "w", encoding="utf-8") as out_file:
        dump_bytecode(target_pyc, out_file)
    print(f"Готово. Байт-код и константы сохранены в {output_py}")

if __name__ == "__main__":
    path = input("Перетащите exe файл сюда или введите путь: ").strip('"')
    extract_and_decompile(path)
