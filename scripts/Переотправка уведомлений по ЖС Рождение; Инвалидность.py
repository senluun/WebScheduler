import psycopg2
import csv
from datetime import datetime
import os

# --- Параметры подключения к БД ---
# Для инвалидов (СПГ)
SPG_HOST = ''         # <-- Укажите хост СПГ
SPG_PORT = '5432'         # <-- Укажите порт СПГ
SPG_DB = ''                # <-- Имя БД СПГ
SPG_USER = '' # <-- Имя пользователя СПГ
SPG_PASS = ''       # <-- Пароль СПГ

# Для ЗАГС
ZAGS_HOST = ''         # <-- Укажите хост ЗАГС
ZAGS_PORT = '5432'         # <-- Укажите порт ЗАГС
ZAGS_DB = ''               # <-- Имя БД ЗАГС
ZAGS_USER = '' # <-- Имя пользователя ЗАГС
ZAGS_PASS = ''       # <-- Пароль ЗАГС

# --- Пути к SQL-скриптам ---
SQL_INV_PATH = 'C:/Users/101-4433/AppData/Roaming/DBeaverData/workspace6/General/Scripts/Уведомления/ПОИСК НЕ ОТПРАВЛЕННЫХ УВЕДОМЛЕНИЙ ИНВАЛИДНОСТЬ.sql'   # <-- Путь к SQL для инвалидов
SQL_BIRTH_ZAGS_PATH = 'C:/Users/101-4433/AppData/Roaming/DBeaverData/workspace6/General/Scripts/Уведомления/ПОИСК НЕ ОТПРАВЛЕННЫХ УВЕДОМЛЕНИЙ РОЖДЕНИЕ ЗАГС.sql' # <-- Путь к SQL для рождения (ЗАГС)
SQL_BIRTH_SPG_PATH = 'C:/Users/101-4433/AppData/Roaming/DBeaverData/workspace6/General/Scripts/Уведомления/ПОИСК НЕ ОТПРАВЛЕННЫХ УВЕДОМЛЕНИЙ РОЖДЕНИЕ СПГ.sql'   # <-- Путь к SQL для рождения (СПГ)

# --- Пути к папкам для сохранения ---
RESULT_INV_DIR = 'C:/Users/101-4433/Downloads/3 - Уведомления'   # <-- Папка для инвалидов
RESULT_BIRTH_DIR = 'C:/Users/101-4433/Downloads/3 - Уведомления' # <-- Папка для рождения

today = datetime.now().strftime('%d.%m.%Y')
result_inv_file = f"{RESULT_INV_DIR}/{today}(INV).csv"
result_birth_file = f"{RESULT_BIRTH_DIR}/{today}(birth).csv"

def execute_sql_script(conn, cursor, sql_script):
    """Выполняет SQL скрипт построчно, обрабатывая каждую команду отдельно"""
    print("Начало выполнения SQL-скрипта...")
    
    # Разбиваем скрипт на отдельные команды
    commands = []
    current_command = ""
    in_quotes = False
    
    for char in sql_script:
        if char == "'" and not in_quotes:
            in_quotes = True
            current_command += char
        elif char == "'" and in_quotes:
            in_quotes = False
            current_command += char
        elif char == ';' and not in_quotes:
            current_command = current_command.strip()
            if current_command:
                commands.append(current_command + ';')
            current_command = ""
        else:
            current_command += char
    
    # Добавляем последнюю команду, если она есть
    current_command = current_command.strip()
    if current_command:
        commands.append(current_command)
    
    # Выполняем команды последовательно
    for i, cmd in enumerate(commands):
        if cmd.strip():
            print(f"Выполняется команда {i+1} из {len(commands)}...")
            try:
                cursor.execute(cmd)
                if cmd.upper().strip().startswith('SELECT'):
                    # Для SELECT не делаем commit, чтобы не терять результаты
                    print(f"Команда SELECT выполнена успешно")
                else:
                    conn.commit()
                    print(f"Команда выполнена и зафиксирована успешно")
            except Exception as e:
                print(f"Ошибка при выполнении команды: {str(e)}")
                conn.rollback()
                raise
    
    print("SQL-скрипт выполнен полностью")
    return cursor

def run_sql_and_save(host, port, db, user, password, sql_path, result_path):
    """Выполняет SQL-скрипт и сохраняет результаты последнего SELECT-запроса"""
    print(f"\n{'='*50}")
    print(f"Обработка файла: {sql_path}")
    print(f"{'='*50}")
    
    # Проверяем, существует ли файл
    if not os.path.exists(sql_path):
        print(f"ОШИБКА: Файл {sql_path} не найден!")
        return
    
    # Читаем SQL-скрипт
    with open(sql_path, 'r', encoding='utf-8') as f:
        sql_script = f.read()
    
    print(f"Подключение к базе данных {db} на {host}:{port}...")
    conn = None
    try:
        conn = psycopg2.connect(
            host=host,
            port=port,
            dbname=db,
            user=user,
            password=password
        )
        print("Подключение установлено успешно")
        
        cursor = conn.cursor()
        
        # Выполняем весь скрипт
        cursor = execute_sql_script(conn, cursor, sql_script)
        
        # Проверяем, был ли последний запрос SELECT
        if cursor.description is not None:
            print("Получение результатов последнего SELECT-запроса...")
            rows = cursor.fetchall()
            print(f"Получено {len(rows)} строк")
            
            if result_path != '/dev/null' and rows:
                # Создаем директорию, если она не существует
                os.makedirs(os.path.dirname(result_path), exist_ok=True)
                
                print(f"Сохранение результатов в {result_path}...")
                with open(result_path, 'w', encoding='utf-8', newline='') as f:
                    writer = csv.writer(f, delimiter='|', quoting=csv.QUOTE_NONE, escapechar='\\')
                    for row in rows:
                        writer.writerow(row)
                print(f"Результаты успешно сохранены")
            elif result_path == '/dev/null':
                print("Результаты не сохраняются (указан /dev/null)")
            else:
                print("Нет данных для сохранения")
        else:
            print("Последний запрос не вернул результатов (не был SELECT)")
        
        cursor.close()
        
    except Exception as e:
        print(f"ОШИБКА: {str(e)}")
        if conn:
            conn.rollback()
        raise
    finally:
        if conn:
            conn.close()
            print("Соединение с базой данных закрыто")

def main():
    print("Начало выполнения скрипта отправки уведомлений")
    print(f"Дата выполнения: {today}")
    
    try:
        # --- Инвалиды ---
        print("\nШАГ 1: Обработка уведомлений по инвалидности")
        run_sql_and_save(
            SPG_HOST, SPG_PORT, SPG_DB, SPG_USER, SPG_PASS,
            SQL_INV_PATH, result_inv_file
        )

        # --- Рождение ---
        print("\nШАГ 2: Обработка уведомлений по рождению (ЗАГС)")
        # 1. Выполнить на ЗАГС (результат не сохраняем)
        run_sql_and_save(
            ZAGS_HOST, ZAGS_PORT, ZAGS_DB, ZAGS_USER, ZAGS_PASS,
            SQL_BIRTH_ZAGS_PATH, '/dev/null'
        )
        
        print("\nШАГ 3: Обработка уведомлений по рождению (СПГ)")
        # 2. Выполнить на СПГ и сохранить результат
        run_sql_and_save(
            SPG_HOST, SPG_PORT, SPG_DB, SPG_USER, SPG_PASS,
            SQL_BIRTH_SPG_PATH, result_birth_file
        )
        
        print("\nВсе операции выполнены успешно!")
        
    except Exception as e:
        print(f"\nПРОГРАММА ЗАВЕРШЕНА С ОШИБКОЙ: {str(e)}")
        return 1
    
    return 0

if __name__ == '__main__':
    exit_code = main()
    print(f"\nПрограмма завершена с кодом: {exit_code}")
    exit(exit_code) 