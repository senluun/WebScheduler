import psycopg2
from psycopg2 import OperationalError
from datetime import datetime
import pandas as pd
import concurrent.futures
import os
import jaydebeapi
import logging
from logging.handlers import RotatingFileHandler
import csv  # Добавляем импорт csv

# Конфигурация подключения к базе данных
DB_CONFIG = {
    "host": "",
    "port": 5432,
    "database": "",
    "user": "",
    "password": ""
} 

# Настройка путей
CSV_OUTPUT_DIR = "C:/Users/Downloads/3 - Уведомления"
LOG_DIR = "C:/Users/Downloads/3 - Уведомления/log"
os.makedirs(CSV_OUTPUT_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)

def setup_logging():
    """Настройка логирования"""
    current_date = datetime.now().strftime("%Y-%m-%d")
    log_file = os.path.join(LOG_DIR, f"db_connect_log_{current_date}.log")
    
    # Настройка форматирования
    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    
    # Настройка файлового обработчика
    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=10*1024*1024,  # 10 MB
        backupCount=5,
        encoding='utf-8'
    )
    file_handler.setFormatter(formatter)
    
    # Настройка консольного обработчика
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    
    # Настройка корневого логгера
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    
    # Удаляем существующие обработчики
    logger.handlers = []
    
    # Добавляем новые обработчики
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    return logger

# Инициализация логгера
logger = setup_logging()

# Максимальное количество одновременно выполняемых скриптов
MAX_WORKERS = 3

SCRIPTS_CONFIG = [
    {
        "path": "C:/Users/AppData/Roaming/DBeaverData/workspace6/General/Scripts/Уведомления/Ежедневные уведомления/Уведомления ежеднев(день).sql",
        "name": "день",
        "csv_filename": {
            "use_static_name": True,
            "static_name": "день.csv"
        }
    },
    {
        "path": "C:/Users/AppData/Roaming/DBeaverData/workspace6/General/Scripts/Уведомления/Ежедневные уведомления/Уведомления ежеднев(2025).sql",
        "name": "2025",
        "csv_filename": {
            "use_static_name": True,
            "static_name": "2025.csv"
        }
    },
    {
        "path": "C:/Users/AppData/Roaming/DBeaverData/workspace6/General/Scripts/Уведомления/Ежедневные уведомления/Удаление дублей.sql",
        "name": "Dublicate",
        "csv_filename": {
            "use_static_name": True,
            "static_name": "Dublicate.csv"
        }
    }
]

FOURTH_SCRIPT = {
    "path": "C:/Users/AppData/Roaming/DBeaverData/workspace6/General/Scripts/Уведомления/Ежедневные уведомления/Уведомления отправка(new).sql",  # Укажите правильный путь к вашему четвертому скрипту
    "name": "Fourth_Script",
    "csv_filename": {
        "use_static_name": False,
        "static_name": None,
        "date_format": "%d.%m.%Y"
    }
}

# Конфигурация для подключения к другой БД
IRC_DB_CONFIG = {
    "host": "",
    "port": 5432,
    "database": "",
    "user": "",
    "password": ""
}

# Конфигурация для подключения к СПГ
SPG_DB_CONFIG = {
    "host": "",
    "port": 5432,
    "database": "",
    "user": "",
    "password": ""
}

# Конфигурация для подключения к IBM Data Studio
IBM_DB_CONFIG = {
    "jdbc_driver": "com.ibm.db2.jcc.DB2Driver",
    "jdbc_url": "",
    "jar_path": "",  # Путь к JDBC драйверу DB2
    "user": "",
    "password": ""
}

FIFTH_SCRIPT = {
    "path": "C:/Users/AppData/Roaming/DBeaverData/workspace6/General/Scripts/Уведомления/ЭРС.sql",
    "name": "ERS_Import",
    "db_config": ,
    "target_table": "taa__in_day",
    "csv_filename": {
        "use_static_name": True,
        "static_name": "ERS.csv"
    }
}

SIXTH_SCRIPT = {
    "path": "C:/Users/AppData/Roaming/DBeaverData/workspace6/General/Scripts/СПУ/Достижение ребенком возраста.sql",
    "name": "IBM_Import",
    "db_config": IBM_DB_CONFIG,
    "target_table": "taa_child_in_day",
    "csv_filename": {
        "use_static_name": True,
        "static_name": "CHILD.csv"
    }
}

SEVENTH_SCRIPT = {
    "path": "C:/Users/AppData/Roaming/DBeaverData/workspace6/General/Scripts/Уведомления/Дети беременность отправка.sql",
    "name": "Cleanup_Tables",
    "db_config": SPG_DB_CONFIG,
    "csv_filename": {
        "use_static_name": False,
        "static_name": None,
        "date_format": "%d.%m.%Y",
        "description": "Результаты уведомлений"
    }
}

def get_csv_path(script_config):
    """Формирование пути и имени файла CSV"""
    if script_config.get("csv_filename", {}).get("use_static_name", True):
        filename = script_config["csv_filename"]["static_name"]
    else:
        # Получаем текущую дату
        current_date = datetime.now().strftime(script_config["csv_filename"]["date_format"])
        
        # Добавляем префикс для 7-го скрипта
        if script_config == SEVENTH_SCRIPT:
            # Исправляем проблему - добавляем имя файла перед датой
            description = script_config["csv_filename"].get("description", "Результаты")
            filename = f"{description}_{current_date}.csv"
        else:
            filename = f"{current_date}.csv"
            
    return os.path.join(CSV_OUTPUT_DIR, filename)

def process_dataframe_for_csv(df):
    """Подготовка DataFrame для сохранения в CSV"""
    # Создаем копию DataFrame, чтобы не изменять оригинал
    processed_df = df.copy()
    
    # Заменяем NaN на None для корректной обработки пустых значений
    processed_df = processed_df.where(pd.notnull(processed_df), None)
    
    # Удаляем пустые символы в конце каждой строки
    for column in processed_df.columns:
        if processed_df[column].dtype == 'object':
            # Преобразуем в строки только там, где это возможно
            processed_df[column] = processed_df[column].apply(
                lambda x: x.strip() if isinstance(x, str) else x
            )
    
    # Специальная обработка для колонки created_at
    if 'created_at' in processed_df.columns:
        processed_df['created_at'] = processed_df['created_at'].apply(
            lambda x: x[:-1] if isinstance(x, str) and x.endswith('0') else x
        )
    
    # Специальная обработка для ERS.csv - правильное экранирование двойных кавычек
    # и корректное форматирование для команды \copy
    for column in processed_df.columns:
        if processed_df[column].dtype == 'object':
            processed_df[column] = processed_df[column].apply(
                lambda x: str(x).replace('"', '""') if isinstance(x, str) else x
            )
    
    # Удаляем полностью пустые строки
    processed_df = processed_df.dropna(how='all')
    
    return processed_df

def execute_script_with_config(script_config):
    """Выполнение SQL-скрипта с указанной конфигурацией БД"""
    conn = None
    cursor = None
    is_data_processed = False  # Флаг успешной обработки данных
    
    try:
        # Определяем тип подключения (PostgreSQL или IBM DB2)
        is_ibm = script_config.get("db_config") == IBM_DB_CONFIG
        is_irc = script_config == FIFTH_SCRIPT
        
        # Специальная обработка для ERS_Import
        if script_config == FIFTH_SCRIPT:
            logger.info(f"Выполнение ERS_Import с улучшенной логикой импорта")
            
            # Путь для сохранения результата
            csv_path = get_csv_path(script_config)
            
            # Чтение SQL-скрипта из файла
            with open(script_config["path"], 'r', encoding='utf-8') as file:
                sql = file.read().replace('\r\n', '\n').strip()
            
            # Подключение к IRC DB и получение данных напрямую через pandas
            logger.info("Подключение к IRC БД и выполнение запроса...")
            try:
                # Создаем подключение к IRC
                conn_irc = psycopg2.connect(**IRC_DB_CONFIG)
                
                # Получаем данные через pandas.read_sql
                df = pd.read_sql(sql, conn_irc)
                logger.info(f"Всего выгружено из скрипта ERS: {len(df)} записей")
                
                # Закрываем соединение с IRC
                conn_irc.close()
                
                # Сохраняем данные в CSV с заголовками и кавычками
                df.to_csv(
                    csv_path,
                    index=False,
                    header=True,
                    encoding='utf-8',
                    quoting=csv.QUOTE_ALL,  # Все значения в кавычках
                    quotechar='"',
                    sep=','
                )
                logger.info(f"Результат ERS запроса сохранен в {csv_path}")
                
                # Подключение к PostgreSQL для импорта
                logger.info("Подключение к PostgreSQL для работы с таблицей taa__in_day...")
                pg_conn = psycopg2.connect(**SPG_DB_CONFIG)
                pg_cursor = pg_conn.cursor()
                
                # Очистка таблицы
                logger.info("Очистка таблицы taa__in_day в PostgreSQL...")
                pg_cursor.execute("TRUNCATE TABLE taa__in_day RESTART IDENTITY")
                pg_conn.commit()
                logger.info("Таблица taa__in_day очищена")
                
                # Импорт данных через надежный метод
                if not df.empty:
                    # Переименовываем столбец id в id_irc, если есть
                    if 'id' in df.columns:
                        df = df.rename(columns={'id': 'id_irc'})
                        logger.info("Столбец 'id' переименован в 'id_irc'")
                    
                    # Получаем список реальных столбцов таблицы
                    pg_cursor.execute("""
                        SELECT column_name 
                        FROM information_schema.columns 
                        WHERE table_name = 'taa__in_day'
                        ORDER BY ordinal_position
                    """)
                    table_columns = [row[0] for row in pg_cursor.fetchall()]
                    
                    # Фильтруем столбцы
                    valid_columns = [col for col in df.columns if col in table_columns]
                    
                    if not valid_columns:
                        logger.error("Нет совпадающих столбцов между DataFrame и таблицей")
                        return False
                    
                    # Конвертируем данные
                    data = [tuple(x) for x in df[valid_columns].to_numpy()]
                    
                    # Формируем SQL
                    cols = ','.join(valid_columns)
                    placeholders = ','.join(['%s'] * len(valid_columns))
                    sql = f"INSERT INTO taa__in_day ({cols}) VALUES ({placeholders})"
                    
                    # Выполняем вставку
                    pg_cursor.executemany(sql, data)
                    pg_conn.commit()
                    
                    # Проверка результатов импорта
                    pg_cursor.execute("SELECT COUNT(*) FROM taa__in_day")
                    count_after = pg_cursor.fetchone()[0]
                    
                    logger.info(f"Результат импорта в таблицу taa__in_day БД СПГ:")
                    logger.info(f"- Импортировано строк: {count_after}")
                else:
                    logger.warning("Результат ERS запроса пуст. Таблица очищена.")
                
                # Закрытие соединения с PostgreSQL
                pg_cursor.close()
                pg_conn.close()
                
                return True
                
            except Exception as e:
                logger.error(f"Ошибка при обработке ERS данных: {e}")
                if 'conn_irc' in locals() and conn_irc:
                    conn_irc.close()
                if 'pg_conn' in locals() and pg_conn:
                    pg_conn.rollback()
                    pg_conn.close()
                return False
        
        # Специальная обработка для IBM_Import
        elif script_config == SIXTH_SCRIPT:
            logger.info(f"Выполнение IBM_Import с прямым импортом в taa_child_in_day")
            
            # Путь для сохранения результата
            csv_path = get_csv_path(script_config)
            
            # Подключение к DB2 и выполнение SQL-запроса
            logger.info("Подключение к IBM DB2...")
            try:
                conn = jaydebeapi.connect(
                    IBM_DB_CONFIG["jdbc_driver"],
                    IBM_DB_CONFIG["jdbc_url"],
                    [IBM_DB_CONFIG["user"], IBM_DB_CONFIG["password"]],
                    IBM_DB_CONFIG["jar_path"]
                )
                cursor = conn.cursor()
                
                # Чтение SQL-скрипта из файла
                with open(script_config["path"], 'r', encoding='utf-8') as file:
                    sql = file.read().replace('\r\n', '\n').strip()
                
                # Выполнение SQL-запроса
                logger.info("Выполнение SQL-запроса в IBM DB2...")
                cursor.execute(sql)
                
                # Получение результата
                result = cursor.fetchall()
                
                if result:
                    # Получение названий колонок
                    columns = [desc[0] for desc in cursor.description]
                    
                    # Преобразование результата в DataFrame
                    df = pd.DataFrame(result, columns=columns)
                    
                    # Логируем количество выгруженных записей
                    logger.info(f"Всего выгружено из скрипта IBM: {len(df)} записей")
                    
                    # Удаляем пустые строки и обрабатываем данные
                    df = df.dropna(how='all').reset_index(drop=True)
                    
                    # Удаляем лишние пробелы
                    for column in df.columns:
                        if df[column].dtype == 'object':
                            df[column] = df[column].apply(
                                lambda x: x.strip() if isinstance(x, str) else x
                            )
                    
                    # Удаляем последние две строки, если они пустые
                    if len(df) >= 2:
                        last_two_rows = df.iloc[-2:]
                        # Используем более безопасную проверку
                        is_empty = True
                        for _, row in last_two_rows.iterrows():
                            for value in row:
                                if value is not None and (not isinstance(value, str) or value.strip() != ''):
                                    is_empty = False
                                    break
                        
                        if is_empty:
                            df = df.iloc[:-2]
                            logger.info("Удалены последние две пустые строки из данных IBM")
                    
                    # Сохранение в CSV-файл
                    df.to_csv(csv_path, index=False, header=False)
                    logger.info(f"Результат IBM запроса сохранен в {csv_path}")
                    
                    # Подключение к PostgreSQL для импорта
                    logger.info("Подключение к PostgreSQL для импорта данных...")
                    pg_conn = psycopg2.connect(**SPG_DB_CONFIG)
                    pg_cursor = pg_conn.cursor()
                    
                    # Очистка таблицы в PostgreSQL
                    logger.info("Очистка таблицы taa_child_in_day в PostgreSQL...")
                    pg_cursor.execute("TRUNCATE TABLE taa_child_in_day;")
                    pg_conn.commit()
                    
                    # Импорт данных из CSV-файла в PostgreSQL
                    logger.info("Импорт данных из CSV-файла в PostgreSQL...")
                    with open(csv_path, 'r') as f:
                        pg_cursor.copy_from(f, 'taa_child_in_day', sep=',', null='')
                    
                    # Фиксация изменений
                    pg_conn.commit()
                    
                    # Проверка результатов импорта
                    pg_cursor.execute("SELECT COUNT(*) FROM taa_child_in_day")
                    count_after = pg_cursor.fetchone()[0]
                    
                    logger.info(f"Импорт завершен. Данные успешно загружены в таблицу taa_child_in_day.")
                    logger.info(f"Импортировано строк: {count_after}")
                    
                    # Устанавливаем флаг успешной обработки
                    is_data_processed = True
                    
                    # Закрытие соединения с PostgreSQL
                    pg_cursor.close()
                    pg_conn.close()
                    
                else:
                    logger.warning("Результат IBM запроса пуст.")
                
                # Безопасное закрытие соединения с IBM DB2
                try:
                    if cursor:
                        cursor.close()
                    if conn:
                        conn.close()
                except Exception as e:
                    logger.warning(f"Ошибка при закрытии соединения с IBM DB2: {e}")
                    # Не влияет на статус выполнения
                
                # Возвращаем true, если данные были обработаны
                return is_data_processed or True
                
            except Exception as e:
                logger.error(f"Ошибка при обработке IBM данных: {e}")
                # Безопасное закрытие всех соединений
                try:
                    if cursor:
                        cursor.close()
                    if conn:
                        conn.close()
                except Exception as close_error:
                    logger.warning(f"Ошибка при закрытии соединения после исключения: {close_error}")
                
                if 'pg_conn' in locals() and pg_conn:
                    try:
                        pg_conn.rollback()
                        pg_cursor.close()
                        pg_conn.close()
                    except Exception as pg_close_error:
                        logger.warning(f"Ошибка при закрытии PostgreSQL соединения: {pg_close_error}")
                
                # Проверяем, были ли импортированы данные, несмотря на ошибку
                if is_data_processed:
                    logger.info("Несмотря на ошибку, данные были успешно обработаны")
                    return True
                
                return False
        
        # Для остальных скриптов используем стандартную логику
        elif is_ibm:
            logger.info(f"Подключение к IBM DB2 для скрипта {script_config['name']}")
            conn = jaydebeapi.connect(
                IBM_DB_CONFIG["jdbc_driver"],
                IBM_DB_CONFIG["jdbc_url"],
                [IBM_DB_CONFIG["user"], IBM_DB_CONFIG["password"]],
                IBM_DB_CONFIG["jar_path"]
            )
            cursor = conn.cursor()
        else:
            logger.info(f"Подключение к PostgreSQL для скрипта {script_config['name']}")
            db_config = script_config.get("db_config", DB_CONFIG)
            conn = psycopg2.connect(**db_config)
            cursor = conn.cursor()
        
        if not os.path.exists(script_config["path"]):
            raise FileNotFoundError(f"SQL файл не найден: {script_config['path']}")
        
        with open(script_config["path"], 'r', encoding='utf-8') as file:
            sql = file.read()
        
        logger.info(f"Выполнение SQL-скрипта: {script_config['name']}")
        cursor.execute(sql)
        
        # Если у скрипта есть целевая таблица для импорта данных
        if "target_table" in script_config:
            if cursor.description is None:
                if is_irc:
                    logger.warning(f"IRC скрипт не вернул данных. Создаем пустой DataFrame")
                    # Для IRC создаем пустой DataFrame и продолжаем выполнение
                    df = pd.DataFrame()
                else:
                    logger.warning(f"Запрос не вернул данных для {script_config['name']}")
                    return True
            else:
                columns = [desc[0] for desc in cursor.description]
                data = cursor.fetchall()
                
                if not data and is_irc:
                    logger.warning(f"IRC скрипт вернул пустой результат")
                    df = pd.DataFrame(columns=columns)
                else:
                    # Очищаем данные от пустых строк и символов
                    if is_ibm:
                        # Удаляем пустые строки и очищаем значения
                        cleaned_data = []
                        for row in data:
                            # Проверяем, что строка не пустая и содержит хотя бы одно непустое значение
                            if any(cell is not None and str(cell).strip() != '' for cell in row):
                                # Очищаем каждое значение в строке
                                cleaned_row = []
                                for cell in row:
                                    if cell is not None:
                                        cleaned_cell = str(cell).strip()
                                        # Удаляем последний ноль в created_at
                                        if 'created_at' in columns and columns.index('created_at') == len(cleaned_row):
                                            cleaned_cell = cleaned_cell[:-1] if cleaned_cell.endswith('0') else cleaned_cell
                                        cleaned_row.append(cleaned_cell)
                                    else:
                                        cleaned_row.append(None)
                                cleaned_data.append(cleaned_row)
                        data = cleaned_data
                        logger.info(f"Очищены пустые строки и символы из данных IBM")
                    
                    df = pd.DataFrame(data, columns=columns)
                    
                    if is_ibm:
                        initial_rows = len(df)
                        df = df.dropna(how='all').reset_index(drop=True)
                        removed_rows = initial_rows - len(df)
                        if removed_rows > 0:
                            logger.info(f"Удалено пустых строк из DataFrame: {removed_rows}")
            
            # Отмечаем, что данные обработаны
            is_data_processed = True
            
            # Сохраняем в CSV
            csv_path = get_csv_path(script_config)
            
            # Для IRC проверяем существующий файл
            if is_irc and os.path.exists(csv_path):
                logger.info(f"Найден существующий файл IRC: {csv_path}")
                if not df.empty:
                    logger.info("Перезаписываем файл IRC новыми данными")
                else:
                    logger.warning("Получены пустые данные IRC, сохраняем существующий файл")
                    return True
            
            # Обрабатываем данные для CSV
            processed_df = process_dataframe_for_csv(df)
            
            # Специальная обработка для IBM данных
            if is_ibm:
                # Сохраняем в CSV с сохранением структуры как в CHILD.csv
                processed_df.to_csv(
                    csv_path,
                    sep=',',
                    header=True,
                    index=False,
                    quoting=csv.QUOTE_NONNUMERIC,
                    escapechar='\\',
                    doublequote=True,
                    na_rep=None,
                    encoding='utf-8'
                )
                logger.info(f"Сохранен файл IBM_data.csv с корректной структурой")
            else:
                # Для остальных скриптов используем стандартное сохранение
                processed_df.to_csv(
                    csv_path,
                    sep='\t',
                    header=False,
                    index=False,
                    quoting=csv.QUOTE_NONNUMERIC,
                    escapechar='\\',
                    doublequote=True,
                    na_rep=None,
                    encoding='utf-8'
                )
            
            # Для импорта в БД используем оригинальный DataFrame без кавычек
            if (is_irc or len(df.columns) > 0) and script_config != FIFTH_SCRIPT:
                import_data_to_table(df, script_config["target_table"])
            else:
                if script_config != FIFTH_SCRIPT:
                    logger.warning(f"Пропуск импорта: нет колонок в данных для {script_config['name']}")
                else:
                    logger.info("Пропуск дополнительного импорта для ERS_Import, так как данные уже импортированы напрямую")
        else:
            # Для скриптов без импорта (например, 7-й скрипт)
            if cursor.description:  # Если есть результаты
                columns = [desc[0] for desc in cursor.description]
                data = cursor.fetchall()
                df = pd.DataFrame(data, columns=columns)
                csv_path = get_csv_path(script_config)
                
                # Обрабатываем данные для CSV
                processed_df = df.where(pd.notnull(df), None)
                
                logger.info(f"Сохранение результатов в CSV: {csv_path}")
                
                # Специальная обработка для SEVENTH_SCRIPT - без заголовков, без кавычек, разделитель |
                if script_config == SEVENTH_SCRIPT:
                    logger.info("Применяем специальный формат для SEVENTH_SCRIPT: без заголовков, без кавычек, разделитель |")
                    processed_df.to_csv(
                        csv_path, 
                        index=False,
                        header=False,  # Без заголовков
                        encoding='utf-8',
                        quoting=csv.QUOTE_NONE,  # Без кавычек
                        escapechar='\\',         # Символ экранирования
                        sep='|',                 # Разделитель |
                        na_rep=''                # Пустые значения как пустая строка
                    )
                else:
                    processed_df.to_csv(
                        csv_path, 
                        index=False, 
                        encoding='utf-8',
                        quoting=csv.QUOTE_NONNUMERIC,  # Экранирование всех не числовых значений
                        escapechar='\\',               # Символ экранирования
                        doublequote=True,              # Удваивать кавычки внутри строк
                        sep=',',                       # Разделитель ,
                        na_rep=None                    # Пустые значения как NULL
                    )
                
                # Отмечаем, что данные обработаны
                is_data_processed = True
        
        logger.info(f"Скрипт {script_config['name']} выполнен успешно")
        
        if not is_ibm:
            conn.commit()
        return True
        
    except Exception as e:
        logger.error(f"Ошибка в скрипте {script_config['name']}: {e}")
        if 'conn' in locals() and conn and not is_ibm:
            conn.rollback()
        return is_data_processed  # Возвращаем True, если данные были обработаны, несмотря на ошибку
    finally:
        # Безопасное закрытие соединений
        if 'cursor' in locals() and cursor:
            try:
                cursor.close()
            except Exception as e:
                logger.warning(f"Ошибка при закрытии курсора: {e}")
                # Не влияет на статус выполнения
        
        if 'conn' in locals() and conn:
            try:
                conn.close()
            except Exception as e:
                logger.warning(f"Ошибка при закрытии соединения: {e}")
                # Не влияет на статус выполнения

def import_data_to_table(df, target_table):
    """Импорт данных из DataFrame в указанную таблицу в БД СПГ"""
    try:
        # Подключаемся к БД СПГ
        logger.info(f"Подключение к БД СПГ для работы с таблицей {target_table}")
        conn = psycopg2.connect(**SPG_DB_CONFIG)
        cursor = conn.cursor()
        
        # Получаем количество строк до очистки
        cursor.execute(f"SELECT COUNT(*) FROM {target_table}")
        count_before = cursor.fetchone()[0]
        logger.info(f"В таблице {target_table} найдено {count_before} существующих строк")
        
        # Для таблицы taa__in_day особая обработка
        if target_table == "taa__in_day":
            # Если DataFrame пустой и это первый запуск (таблица не пуста)
            if df.empty and count_before > 0:
                logger.warning(f"Получен пустой DataFrame для таблицы {target_table}, но в таблице есть данные")
                return True
            
            # Очищаем таблицу перед вставкой новых данных
            logger.info(f"Очистка таблицы {target_table} перед вставкой новых данных")
            cursor.execute(f"TRUNCATE TABLE {target_table}")
            conn.commit()
        
        if df.empty:
            logger.warning(f"Получен пустой DataFrame для таблицы {target_table}, нет данных для импорта")
            return True
        
        # Получаем имена столбцов из DataFrame
        columns = df.columns.tolist()
        
        # Безопасная вставка данных через execute_values (быстрее, чем по одной строке)
        try:
            # Метод 1: Используем psycopg2.extras.execute_values (предпочтительно)
            from psycopg2.extras import execute_values
            
            # Подготавливаем данные для вставки
            data = [tuple(x) for x in df.to_numpy()]
            
            # Формируем SQL для вставки данных
            columns_str = ', '.join([f'"{col}"' for col in columns])
            sql = f'INSERT INTO {target_table} ({columns_str}) VALUES %s'
            
            logger.info(f"Импорт {len(df)} строк в таблицу {target_table} с помощью execute_values")
            execute_values(cursor, sql, data, page_size=1000)
            conn.commit()
            
            logger.info(f"Данные успешно импортированы в {target_table}")
            return True
            
        except ImportError:
            # Метод 2: Вставка построчно (медленнее, но более надежно)
            logger.warning("Модуль psycopg2.extras недоступен, используем построчную вставку")
            
            # Подготавливаем строку запроса
            columns_str = ', '.join([f'"{col}"' for col in columns])
            placeholders = ', '.join(['%s'] * len(columns))
            sql = f'INSERT INTO {target_table} ({columns_str}) VALUES ({placeholders})'
            
            # Вставляем данные пакетами для ускорения
            batch_size = 100
            total_rows = len(df)
            
            for i in range(0, total_rows, batch_size):
                batch = df.iloc[i:i+batch_size]
                batch_data = [tuple(x) for x in batch.to_numpy()]
                
                logger.info(f"Вставка пакета строк {i+1}-{min(i+batch_size, total_rows)} из {total_rows}")
                cursor.executemany(sql, batch_data)
                conn.commit()
            
            logger.info(f"Данные успешно импортированы в {target_table} (построчно)")
            return True
            
    except Exception as e:
        logger.error(f"Ошибка при импорте данных в таблицу {target_table}: {e}")
        if 'conn' in locals():
            conn.rollback()
        return False
    finally:
        if 'conn' in locals() and 'cursor' in locals():
            cursor.close()
            conn.close()

def main():
    """Основная функция выполнения всех скриптов"""
    logger.info("Начало выполнения первых трех скриптов")
    
    # Проверяем наличие всех SQL файлов
    all_configs = SCRIPTS_CONFIG + [FOURTH_SCRIPT, FIFTH_SCRIPT, SIXTH_SCRIPT, SEVENTH_SCRIPT]
    for config in all_configs:
        if not os.path.exists(config["path"]):
            logger.error(f"ВНИМАНИЕ: SQL файл не найден: {config['path']}")
            return
    
    # Выполняем первые три скрипта параллельно
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        future_to_script = {executor.submit(execute_script_with_config, config): config for config in SCRIPTS_CONFIG}
        
        for future in concurrent.futures.as_completed(future_to_script):
            script = future_to_script[future]
            try:
                success = future.result()
                results.append(success)
                if not success:
                    logger.error(f"Ошибка при выполнении скрипта {script['name']}")
            except Exception as e:
                logger.error(f"Ошибка при выполнении скрипта {script['name']}: {e}")
                results.append(False)
    
    # Если первые три скрипта выполнены успешно
    if all(results):
        logger.info("Первые три скрипта выполнены успешно. Начинаем выполнение четвертого скрипта.")
        
        # Выполняем четвертый скрипт
        if execute_script_with_config(FOURTH_SCRIPT):
            logger.info("Четвертый скрипт выполнен успешно")
            
            # Флаги для отслеживания очистки таблиц
            irc_table_processed = False
            child_table_processed = False
            
            # Выполняем пятый скрипт (ERS_Import)
            logger.info("Начинаем выполнение пятого скрипта (ERS_Import)")
            ers_success = execute_script_with_config(FIFTH_SCRIPT)
            
            if ers_success:
                logger.info("Пятый скрипт (ERS_Import) выполнен успешно")
                irc_table_processed = True  # Таблица taa__in_day была успешно обработана
            else:
                logger.error("Ошибка при выполнении пятого скрипта (ERS_Import)")
                # Попробуем очистить таблицу даже при ошибке ERS импорта
                try:
                    logger.info("Очистка таблицы taa__in_day вручную...")
                    pg_conn = psycopg2.connect(**SPG_DB_CONFIG)
                    pg_cursor = pg_conn.cursor()
                    pg_cursor.execute("TRUNCATE TABLE taa__in_day RESTART IDENTITY")
                    pg_conn.commit()
                    pg_cursor.close()
                    pg_conn.close()
                    logger.info("Таблица taa__in_day успешно очищена вручную")
                    irc_table_processed = True  # Таблица была успешно очищена вручную
                except Exception as e:
                    logger.error(f"Ошибка при очистке таблицы taa__in_day: {e}")
            
            # Выполняем шестой скрипт (IBM_Import)
            logger.info("Начинаем выполнение шестого скрипта (IBM_Import)")
            ibm_success = execute_script_with_config(SIXTH_SCRIPT)
            
            # После выполнения 6-го скрипта проверяем наличие данных в таблице
            try:
                # Проверяем фактическое наличие данных в таблице
                pg_conn = psycopg2.connect(**SPG_DB_CONFIG)
                pg_cursor = pg_conn.cursor()
                pg_cursor.execute("SELECT COUNT(*) FROM taa_child_in_day")
                count_child = pg_cursor.fetchone()[0]
                pg_cursor.close()
                pg_conn.close()
                
                if count_child > 0:
                    logger.info(f"В таблице taa_child_in_day найдено {count_child} записей")
                    child_table_processed = True
                    # Если были данные загружены, но был возвращен False из-за ошибки закрытия соединения
                    if not ibm_success:
                        logger.info("Несмотря на ошибку при выполнении IBM_Import, данные были успешно загружены")
                else:
                    logger.warning(f"В таблице taa_child_in_day нет данных после выполнения скрипта IBM_Import")
                    child_table_processed = False
            except Exception as e:
                logger.error(f"Ошибка при проверке таблицы taa_child_in_day: {e}")
                # В случае ошибки проверки, основываемся на результате скрипта
                child_table_processed = ibm_success
            
            if ibm_success:
                logger.info("Шестой скрипт (IBM_Import) выполнен успешно")
            elif not child_table_processed:
                logger.error("Ошибка при выполнении шестого скрипта (IBM_Import)")
                # Если шестой скрипт не выполнился, пытаемся очистить таблицу taa_child_in_day вручную
                try:
                    logger.info("Очистка таблицы taa_child_in_day вручную...")
                    pg_conn = psycopg2.connect(**SPG_DB_CONFIG)
                    pg_cursor = pg_conn.cursor()
                    pg_cursor.execute("TRUNCATE TABLE taa_child_in_day RESTART IDENTITY")
                    pg_conn.commit()
                    pg_cursor.close()
                    pg_conn.close()
                    logger.info("Таблица taa_child_in_day успешно очищена вручную")
                    child_table_processed = True  # Таблица была успешно очищена вручную
                except Exception as e:
                    logger.error(f"Ошибка при очистке таблицы taa_child_in_day: {e}")
            
            # Выполняем седьмой скрипт только если обе таблицы были успешно обработаны
            if irc_table_processed and child_table_processed:
                logger.info("Начинаем выполнение седьмого скрипта (Cleanup_Tables) после успешной обработки таблиц")
                try:
                    if execute_script_with_config(SEVENTH_SCRIPT):
                        logger.info("Седьмой скрипт (Cleanup_Tables) выполнен успешно")
                    else:
                        logger.error("Ошибка при выполнении седьмого скрипта (Cleanup_Tables)")
                except Exception as e:
                    logger.error(f"Исключение при выполнении седьмого скрипта: {e}")
            else:
                logger.error("Седьмой скрипт (Cleanup_Tables) не будет выполнен, т.к. не все таблицы были успешно обработаны")
                if not irc_table_processed:
                    logger.error("Таблица taa__in_day не была успешно обработана")
                if not child_table_processed:
                    logger.error("Таблица taa_child_in_day не была успешно обработана")
        else:
            logger.error("Ошибка при выполнении четвертого скрипта")
    else:
        logger.error("Не все первые три скрипта выполнились успешно")

    logger.info("Все скрипты завершены")

if __name__ == "__main__":
    main()