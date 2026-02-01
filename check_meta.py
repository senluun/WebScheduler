import os
import json

SQL_SCRIPTS_DIR = r"C:\\Users\\AppData\\Roaming\\DBeaverData\\workspace6\\General\\Scripts"
META_DIR = os.path.join(SQL_SCRIPTS_DIR, '.meta')

print(f"Проверка директории метаданных: {META_DIR}")
print(f"Директория существует: {os.path.exists(META_DIR)}")

if os.path.exists(META_DIR):
    print("\nСписок файлов метаданных:")
    try:
        for file in os.listdir(META_DIR):
            file_path = os.path.join(META_DIR, file)
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    meta_data = json.load(f)
                print(f"  - {file}: {meta_data}")
            except Exception as e:
                print(f"  - {file}: Ошибка чтения: {e}")
    except Exception as e:
        print(f"Ошибка при перечислении файлов: {e}")
else:
    # Создаем директорию и тестовый файл
    try:
        os.makedirs(META_DIR, exist_ok=True)
        print(f"Директория создана: {os.path.exists(META_DIR)}")
        
        test_file = os.path.join(META_DIR, 'test.json')
        meta_data = {
            'last_editor': 'test_user',
            'last_edit_time': '11.06.2024 12:00'
        }
        with open(test_file, 'w', encoding='utf-8') as f:
            json.dump(meta_data, f, ensure_ascii=False)
        print(f"Тестовый файл создан: {os.path.exists(test_file)}")
        
        with open(test_file, 'r', encoding='utf-8') as f:
            content = json.load(f)
        print(f"Содержимое тестового файла: {content}")
    except Exception as e:
        print(f"Ошибка при создании тестовых данных: {e}")

# Проверяем пути скриптов SQL
print("\nПроверка директории скриптов SQL:")
print(f"Директория существует: {os.path.exists(SQL_SCRIPTS_DIR)}")

if os.path.exists(SQL_SCRIPTS_DIR):
    print("\nСписок файлов SQL:")
    try:
        sql_files = []
        for root, dirs, files in os.walk(SQL_SCRIPTS_DIR):
            for file in files:
                if file.endswith('.sql'):
                    sql_files.append(os.path.join(root, file))
        
        # Выводим только первые 5 файлов
        for i, file in enumerate(sql_files[:5]):
            print(f"  - {file}")
        
        if len(sql_files) > 5:
            print(f"  ... и еще {len(sql_files) - 5} файлов")
    except Exception as e:
        print(f"Ошибка при перечислении файлов SQL: {e}") 