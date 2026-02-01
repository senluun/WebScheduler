import psycopg2
import csv
from datetime import datetime

# --- Параметры подключения к БД ---
DB_HOST = ''         # <-- Укажите хост
DB_PORT = '5432'         # <-- Укажите порт
DB_NAME = ''      # <-- Имя БД
DB_USER = '' # <-- Имя пользователя
DB_PASS = ''       # <-- Пароль

# --- Пути к файлам ---
SQL_FILE_PATH = 'C:/Users/AppData/Roaming/DBeaverData/workspace6/General/Scripts/Уведомления/Для переотправки уведомлений.sql'      # <-- Путь к SQL-скрипту
RESULT_FILE_DIR = 'C:/Users/Downloads/3 - Уведомления'   # <-- Папка для сохранения результата

# --- Имя файла ---
today = datetime.now().strftime('%d.%m.%Y')
result_file = f"{RESULT_FILE_DIR}/{today}(ошибки).csv"

def main():
    # Чтение SQL-скрипта
    with open(SQL_FILE_PATH, 'r', encoding='utf-8') as f:
        sql = f.read()

    # Подключение к БД
    conn = psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASS
    )
    cur = conn.cursor()

    # Выполнение SQL-скрипта
    cur.execute(sql)
    rows = cur.fetchall()

    # Сохранение результата
    with open(result_file, 'w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f, delimiter='|', quoting=csv.QUOTE_NONE, escapechar='\\')
        for row in rows:
            writer.writerow(row)

    # Закрытие соединения
    cur.close()
    conn.close()

if __name__ == '__main__':
    main()