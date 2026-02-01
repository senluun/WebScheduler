import psycopg2
from psycopg2 import OperationalError
from datetime import datetime
import pandas as pd
import concurrent.futures
import os
import csv

# Конфигурация подключения к базе данных
DB_CONFIG = {
    "host": "",
    "port": 5432,
    "database": "",
    "user": "",
    "password": ""
}

# Настройка пути сохранения CSV файлов
CSV_OUTPUT_DIR = r"C:\Users\101-4433\Downloads\2 - Рейтинг регионов"
os.makedirs(CSV_OUTPUT_DIR, exist_ok=True)

# Максимальное количество одновременно выполняемых скриптов
MAX_WORKERS = 3

SCRIPTS_CONFIG = [
    {
        "path": "C:/Users/AppData/Roaming/DBeaverData/workspace6/General/Scripts/Рейтинг регионов/lmsp_condition.sql",
        "name": "LMSZ_condition",
        "csv_filename": {
            "use_static_name": True,
            "static_name": "LMSZ_condition.csv"
        }
    },
    {
        "path": "C:/Users/AppData/Roaming/DBeaverData/workspace6/General/Scripts/Рейтинг регионов/Pres_Poit_valid.sql",
        "name": "Pres_Poit_valid",
        "csv_filename": {
            "use_static_name": True,
            "static_name": "Pres_Poit_valid.csv"
        }
    },
    {
        "path": "C:/Users/AppData/Roaming/DBeaverData/workspace6/General/Scripts/Рейтинг регионов/Rating_region.sql",
        "name": "Rating_region",
        "csv_filename": {
            "use_static_name": True,
            "static_name": "Rating_region.csv"
        }
    }
]


def get_csv_path(script_config):
    """Формирование пути и имени файла CSV"""
    filename = script_config["csv_filename"]["static_name"]
    return os.path.join(CSV_OUTPUT_DIR, filename)

def execute_script(script_config):
    """Выполнение SQL-скрипта и сохранение результатов в CSV"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        # Проверяем существование SQL файла
        if not os.path.exists(script_config["path"]):
            raise FileNotFoundError(f"SQL файл не найден: {script_config['path']}")
        
        with open(script_config["path"], 'r', encoding='utf-8') as file:
            sql = file.read()
        
        cursor.execute(sql)
        
        # Получаем названия колонок
        columns = [desc[0] for desc in cursor.description]
        
        # Получаем данные
        data = cursor.fetchall()
        
        # Создаем DataFrame и сохраняем в CSV с экранированием
        df = pd.DataFrame(data, columns=columns)
        csv_path = get_csv_path(script_config)
        
        # Сохраняем с правильным экранированием
        df = df.fillna('NULL')
        df.to_csv(
            csv_path, 
            index=False, 
            encoding='utf-8',
            quoting=csv.QUOTE_NONNUMERIC,  # Экранирование всех не числовых значений
            escapechar='\\',               # Символ экранирования
            doublequote=True,              # Удваивать кавычки внутри строк
            sep=',',                       # Разделитель ,
            na_rep=None
        )
        
        print(f"[{datetime.now()}] Скрипт {script_config['name']} выполнен успешно")
        print(f"Результаты сохранены в {csv_path}")
        
        conn.commit()
        return True
        
    except OperationalError as e:
        print(f"Ошибка подключения при выполнении {script_config['name']}: {e}")
        return False
    except Exception as e:
        print(f"Ошибка в скрипте {script_config['name']}: {e}")
        if 'conn' in locals():
            conn.rollback()
        return False
    finally:
        if 'conn' in locals():
            cursor.close()
            conn.close()

def main():
    """Основная функция выполнения всех скриптов"""
    print(f"[{datetime.now()}] Начало выполнения скриптов")
    
    # Проверяем наличие SQL файлов перед запуском
    for config in SCRIPTS_CONFIG:
        if not os.path.exists(config["path"]):
            print(f"ВНИМАНИЕ: SQL файл не найден: {config['path']}")
    
    # Параллельное выполнение скриптов
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        executor.map(execute_script, SCRIPTS_CONFIG)
    
    print(f"[{datetime.now()}] Все скрипты выполнены")

if __name__ == "__main__":
    main()