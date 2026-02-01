import os
import csv
import logging
import pandas as pd
import psycopg2
from datetime import datetime

# Директории для логов
LOG_DIR = 'C:/Users/Downloads/1 - ЖС/Логи'
LOG_FILE = os.path.join(LOG_DIR, 'ls_events.log')

# Создаём директорию для логов, если её нет
os.makedirs(LOG_DIR, exist_ok=True)

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE, encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('LS_Events')

# *************** НАСТРОЙКИ ПУТЕЙ К СКРИПТАМ И РЕЗУЛЬТАТАМ ***************
# Задайте здесь пути к SQL-скриптам и директории для результатов

# Путь к директории с SQL-скриптами
SQL_SCRIPTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'C:/Users/AppData/Roaming/DBeaverData/workspace6/General/Scripts/ЖС/Auto')

# Пути к SQL-скриптам для ЖС "Рождение"
BIRTH_SQL_SCRIPT = os.path.join(SQL_SCRIPTS_DIR, 'ЖС и ШВР.sql')

# Пути к SQL-скриптам для ЖС "Инвалидность"
DISABILITY_KPPS_SCRIPT = os.path.join(SQL_SCRIPTS_DIR, 'kpps.sql')
DISABILITY_SPG_SCRIPT = os.path.join(SQL_SCRIPTS_DIR, 'ЖС Инвалидность.sql')

# Пути к SQL-скриптам для ЖС "Беременность"
PREGNANCY_SCRIPT1 = os.path.join(SQL_SCRIPTS_DIR, '1 - Беременность Уведомления.sql')
PREGNANCY_SCRIPT2 = os.path.join(SQL_SCRIPTS_DIR, '2 - Беременность СТАТИСТИКА.sql')

# Пути к SQL-скриптам для ЖС "Дети"
CHILDREN_SCRIPT1 = os.path.join(SQL_SCRIPTS_DIR, '1 - Дети Уведомления.sql')
CHILDREN_SCRIPT2 = os.path.join(SQL_SCRIPTS_DIR, '2 - Дети СТАТИСТИКА.sql')

# Путь к директории для сохранения результатов
OUTPUT_DIR = 'C:/Users/Downloads/1 - ЖС'

# *************** НАСТРОЙКИ ПОДКЛЮЧЕНИЯ К БАЗАМ ДАННЫХ ***************
# Конфигурация подключения к базе данных СПГ
SPG_DB_CONFIG = {
    "host": "",
    "port": "5432",
    "database": "",
    "user": "",
    "password": ""
}

# Конфигурация подключения к базе данных КППС
KPPS_DB_CONFIG = {
    "host": "",
    "port": "5432",
    "database": "",
    "user": "",
    "password": ""
}

def execute_sql_query(db_config, sql_path, custom_query=None):
    """Выполнение SQL-запроса из файла или строки и возвращение результата"""
    try:
        if custom_query:
            logger.info(f"Выполнение пользовательского SQL-запроса")
            sql = custom_query
        else:
            logger.info(f"Выполнение скрипта из файла: {sql_path}")
            
            # Проверяем наличие файла SQL-скрипта
            if not os.path.exists(sql_path):
                raise FileNotFoundError(f"SQL файл не найден: {sql_path}")
            
            # Чтение SQL-скрипта
            with open(sql_path, 'r', encoding='utf-8') as file:
                sql = file.read().replace('\r\n', '\n').strip()
        
        # Подключение к базе данных
        conn = psycopg2.connect(**db_config)
        cursor = conn.cursor()
        
        # Выполнение SQL-запроса
        cursor.execute(sql)
        
        # Проверяем, есть ли результаты запроса
        if cursor.description:
            columns = [desc[0] for desc in cursor.description]
            data = cursor.fetchall()
            df = pd.DataFrame(data, columns=columns)
            logger.info(f"Получено строк: {len(df)}")
            return df
        else:
            logger.info("Запрос не вернул данных")
            return pd.DataFrame()
        
    except Exception as e:
        query_info = sql_path if sql_path else "пользовательский запрос"
        logger.error(f"Ошибка при выполнении SQL скрипта {query_info}: {str(e)}")
        return pd.DataFrame()
    finally:
        if 'conn' in locals():
            conn.commit()  # Фиксируем изменения (для INSERT, UPDATE, DELETE)
            cursor.close()
            conn.close()

def save_results_to_csv(df, output_dir, filename, is_birth_event=False):
    """Сохранение результатов в CSV файл"""
    if df.empty:
        logger.warning(f"Нет данных для сохранения в {filename}")
        # Создадим пустой CSV-файл для совместимости
        try:
            csv_path = os.path.join(output_dir, f"{filename}.csv")
            with open(csv_path, 'w', encoding='utf-8', newline='') as f:
                f.write("# Пустой результат запроса\n")
            logger.info(f"Создан пустой файл: {csv_path}")
            return True
        except Exception as e:
            logger.error(f"Ошибка при создании пустого файла {filename}: {str(e)}")
            return False
    
    try:
        # Путь для сохранения CSV файла
        csv_path = os.path.join(output_dir, f"{filename}.csv")
        
        # Обработка данных для CSV
        processed_df = df.copy()
        
        # Заменяем NaN значения на None
        processed_df = processed_df.where(pd.notnull(processed_df), None)
        
        # Заменяем пустые строки на None
        for column in processed_df.columns:
            if processed_df[column].dtype == object:  # Проверяем, является ли колонка строковой
                processed_df[column] = processed_df[column].apply(
                    lambda x: None if isinstance(x, str) and x.strip() == "" else 
                             (x.strip() if isinstance(x, str) else x)
                )
        
        # Используем пустую строку для NaN в событии Рождение, 
        # и 'NULL' для всех остальных событий
        na_repr = '' if is_birth_event else 'NULL'
        
        # Сохраняем в CSV
        processed_df.to_csv(
            csv_path,
            index=False,
            encoding='utf-8',
            quoting=csv.QUOTE_NONNUMERIC,
            escapechar='\\',
            doublequote=True,
            sep=',',
            na_rep=na_repr
        )
        
        logger.info(f"Результаты сохранены в {csv_path} с na_rep='{na_repr}'")
        return True
    
    except Exception as e:
        logger.error(f"Ошибка при сохранении результатов в CSV: {str(e)}")
        return False

def process_birth_event():
    """Обработка жизненного события "Рождение" """
    logger.info("Начало обработки события 'Рождение'")
    
    try:
        # Выполнение SQL-скрипта в подсистеме СПГ
        results = execute_sql_query(SPG_DB_CONFIG, BIRTH_SQL_SCRIPT)
        
        # Получаем данные напрямую из таблиц taa_shvr и taa_ls_birth в СПГ
        logger.info("Получение данных из таблицы taa_shvr")
        shvr_query = "SELECT * FROM taa_shvr"
        taa_shvr_df = execute_sql_query(SPG_DB_CONFIG, None, custom_query=shvr_query)
        
        logger.info("Получение данных из таблицы taa_ls_birth")
        birth_query = "SELECT * FROM taa_ls_birth"
        taa_ls_birth_df = execute_sql_query(SPG_DB_CONFIG, None, custom_query=birth_query)
        
        # Сохраняем результаты из таблиц (с флагом is_birth_event=True)
        save_success_shvr = save_results_to_csv(taa_shvr_df, OUTPUT_DIR, "shvr", is_birth_event=True)
        save_success_birth = save_results_to_csv(taa_ls_birth_df, OUTPUT_DIR, "ls_birth", is_birth_event=True)
        
        # Дополнительно сохраняем результаты запроса, если он вернул данные
        if not results.empty:
            save_results_to_csv(results, OUTPUT_DIR, "birth_results", is_birth_event=True)
        
        return save_success_shvr and save_success_birth
    
    except Exception as e:
        logger.error(f"Ошибка при обработке события 'Рождение': {str(e)}")
        return False

def process_disability_event():
    """Обработка жизненного события "Инвалидность" """
    logger.info("Начало обработки события 'Инвалидность'")
    
    try:
        # Шаг 1: Выполнение скрипта на подсистеме КППС
        logger.info("Выполнение скрипта на подсистеме КППС")
        kpps_results = execute_sql_query(KPPS_DB_CONFIG, DISABILITY_KPPS_SCRIPT)
        
        if kpps_results.empty:
            logger.warning("Не получены данные из КППС для события 'Инвалидность'")
            return False
        
        # Проверяем и переименовываем колонки, если необходимо
        # Переименование первой колонки в msg_create для совместимости
        if 'msg_create' not in kpps_results.columns:
            # Получаем имя первой колонки
            first_column = kpps_results.columns[0]
            logger.info(f"Переименование колонки '{first_column}' в 'msg_create' для совместимости")
            kpps_results.rename(columns={first_column: 'msg_create'}, inplace=True)
        
        # Оптимизированный импорт данных в таблицу 
        logger.info("Оптимизированный импорт данных из КППС в таблицу  в СПГ")
        
        try:
            # Создаем временный CSV-файл с данными
            temp_csv_path = os.path.join(OUTPUT_DIR, "temp_kpps_data.csv")
            kpps_results.to_csv(temp_csv_path, index=False, header=True, encoding='utf-8')
            logger.info(f"Данные КППС временно сохранены в {temp_csv_path}")
            
            # Подключение к СПГ для импорта данных
            conn = psycopg2.connect(**SPG_DB_CONFIG)
            cursor = conn.cursor()
            
            # Очистка таблицы 
            cursor.execute("DELETE FROM ")
            conn.commit()
            logger.info("Таблица  очищена")
            
            # Используем SQL COPY для быстрого импорта из CSV
            # Получаем список колонок для формирования SQL запроса
            columns = kpps_results.columns
            columns_str = ', '.join([f'"{col}"' for col in columns])
            
            # Открываем CSV файл и импортируем данные
            with open(temp_csv_path, 'r', encoding='utf-8') as f:
                # Пропускаем заголовок
                next(f)
                # Выполняем COPY
                cursor.copy_expert(
                    f"COPY  ({columns_str}) FROM STDIN WITH CSV NULL 'NULL'", 
                    f
                )
            
            # Фиксация изменений
            conn.commit()
            logger.info(f"Импортировано {len(kpps_results)} строк в таблицу  с помощью COPY")
            
            # Удаляем временный файл
            os.remove(temp_csv_path)
            logger.info(f"Временный файл {temp_csv_path} удален")
            
        except Exception as e:
            logger.error(f"Ошибка при оптимизированном импорте данных в таблицу : {str(e)}")
            logger.info("Переключение на альтернативный метод импорта...")
            
            try:
                # Если COPY не сработал, попробуем выполнить массовый INSERT
                if 'conn' in locals() and conn:
                    # Если соединение уже существует, делаем новое
                    if not conn.closed:
                        conn.close()
                
                conn = psycopg2.connect(**SPG_DB_CONFIG)
                cursor = conn.cursor()
                
                # Очистка таблицы , если она не была очищена ранее
                cursor.execute("DELETE FROM ")
                
                # Формируем один большой INSERT запрос вместо множества маленьких
                columns = kpps_results.columns
                values_list = []
                
                for _, row in kpps_results.iterrows():
                    # Преобразуем строку DataFrame в список значений, обрабатывая None
                    row_values = []
                    for column in columns:
                        value = row[column]
                        if pd.isna(value):
                            row_values.append("NULL")
                        elif isinstance(value, str):
                            # Экранируем кавычки
                            value = value.replace("'", "''")
                            row_values.append(f"'{value}'")
                        else:
                            row_values.append(str(value))
                    
                    values_str = "(" + ", ".join(row_values) + ")"
                    values_list.append(values_str)
                
                # Ограничиваем размер пакета до 1000 строк для эффективности
                batch_size = 1000
                for i in range(0, len(values_list), batch_size):
                    batch_values = values_list[i:i+batch_size]
                    batch_values_str = ", ".join(batch_values)
                    columns_str = ', '.join([f'"{col}"' for col in columns])
                    insert_query = f'INSERT INTO  ({columns_str}) VALUES {batch_values_str}'
                    cursor.execute(insert_query)
                    
                    # Фиксируем каждый пакет
                    conn.commit()
                    logger.info(f"Импортирован пакет {i//batch_size + 1} из {(len(values_list) - 1)//batch_size + 1}")
                
                logger.info(f"Импортировано {len(kpps_results)} строк в таблицу  пакетным методом")
                
            except Exception as e2:
                logger.error(f"Ошибка при альтернативном импорте данных: {str(e2)}")
                if 'conn' in locals() and conn and not conn.closed:
                    conn.rollback()
                return False
        finally:
            if 'conn' in locals() and conn and not conn.closed:
                cursor.close()
                conn.close()
        
        # Шаг 3: Выполнение второго скрипта на подсистеме СПГ
        logger.info("Выполнение второго скрипта на подсистеме СПГ")
        spg_results = execute_sql_query(SPG_DB_CONFIG, DISABILITY_SPG_SCRIPT)
        
        if spg_results.empty:
            logger.warning("Не получены данные из СПГ для события 'Инвалидность'")
            return False
        
        # Сохранение результатов (с флагом is_birth_event=False для использования 'NULL')
        save_success = save_results_to_csv(spg_results, OUTPUT_DIR, "INV", is_birth_event=False)
        return save_success
        
    except Exception as e:
        logger.error(f"Ошибка при обработке события 'Инвалидность': {str(e)}")
        return False

def process_pregnancy_event():
    """Обработка жизненного события "Беременность" """
    logger.info("Начало обработки события 'Беременность'")
    
    try:
        # Выполнение первого скрипта в СПГ
        logger.info("Выполнение первого скрипта 'Беременность' в СПГ")
        results1 = execute_sql_query(SPG_DB_CONFIG, PREGNANCY_SCRIPT1)
        
        if not results1.empty:
            # Сохранение результатов первого скрипта (с is_birth_event=False)
            save_success1 = save_results_to_csv(results1, OUTPUT_DIR, "Уведомления", is_birth_event=False)
            logger.info(f"Сохранение результатов первого скрипта: {'Успешно' if save_success1 else 'Ошибка'}")
        else:
            logger.warning("Первый скрипт 'Беременность' не вернул данных")
            save_success1 = False
        
        # Выполнение второго скрипта в СПГ
        logger.info("Выполнение второго скрипта 'Беременность' в СПГ")
        results2 = execute_sql_query(SPG_DB_CONFIG, PREGNANCY_SCRIPT2)
        
        if not results2.empty:
            # Сохранение результатов второго скрипта (с is_birth_event=False)
            save_success2 = save_results_to_csv(results2, OUTPUT_DIR, "ЖС_Беременность", is_birth_event=False)
            logger.info(f"Сохранение результатов второго скрипта: {'Успешно' if save_success2 else 'Ошибка'}")
        else:
            logger.warning("Второй скрипт 'Беременность' не вернул данных")
            save_success2 = False
        
        return save_success1 or save_success2  # Успех, если хотя бы один скрипт вернул результаты
        
    except Exception as e:
        logger.error(f"Ошибка при обработке события 'Беременность': {str(e)}")
        return False

def process_children_event():
    """Обработка жизненного события "Дети" """
    logger.info("Начало обработки события 'Дети'")
    
    try:
        # Выполнение первого скрипта в СПГ
        logger.info("Выполнение первого скрипта 'Дети' в СПГ")
        results1 = execute_sql_query(SPG_DB_CONFIG, CHILDREN_SCRIPT1)
        
        if not results1.empty:
            # Заменяем пустые строки на None перед сохранением
            for column in results1.columns:
                if results1[column].dtype == object:
                    results1[column] = results1[column].apply(
                        lambda x: None if isinstance(x, str) and x.strip() == "" else x
                    )
            
            # Сохранение результатов первого скрипта (с is_birth_event=False)
            save_success1 = save_results_to_csv(results1, OUTPUT_DIR, "Уведомления_Д", is_birth_event=False)
            logger.info(f"Сохранение результатов первого скрипта: {'Успешно' if save_success1 else 'Ошибка'}")
        else:
            logger.warning("Первый скрипт 'Дети' не вернул данных")
            save_success1 = False
        
        # Выполнение второго скрипта в СПГ
        logger.info("Выполнение второго скрипта 'Дети' в СПГ")
        results2 = execute_sql_query(SPG_DB_CONFIG, CHILDREN_SCRIPT2)
        
        # Безопасное сохранение результатов
        save_success2 = False
        if not results2.empty:
            try:
                # Сохраняем напрямую, избегая проблем с dtype
                csv_path = os.path.join(OUTPUT_DIR, "ЖС_Дети.csv")
                
                # Заменяем пустые строки на None
                for column in results2.columns:
                    # Проверяем, может ли колонка содержать строки
                    try:
                        if results2[column].dtype == object:
                            results2[column] = results2[column].apply(
                                lambda x: None if isinstance(x, str) and x.strip() == "" else x
                            )
                    except (AttributeError, TypeError):
                        logger.warning(f"Не удалось обработать колонку {column}, пропускаем")
                
                # Прямое сохранение в CSV с использованием 'NULL' для NA значений
                results2.to_csv(
                    csv_path,
                    index=False,
                    encoding='utf-8',
                    quoting=csv.QUOTE_NONNUMERIC,
                    na_rep='NULL'
                )
                logger.info(f"Результаты сохранены прямым методом в {csv_path} с na_rep='NULL'")
                save_success2 = True
            except Exception as e:
                logger.error(f"Ошибка при сохранении ЖС_Дети: {str(e)}")
                
                # Запасной вариант - сохраняем как есть без обработки
                try:
                    logger.info("Попытка сохранения без обработки данных")
                    results2.to_csv(csv_path, index=False, na_rep='NULL')
                    logger.info(f"Результаты сохранены альтернативным методом в {csv_path}")
                    save_success2 = True
                except Exception as e2:
                    logger.error(f"Не удалось сохранить результаты вторым способом: {str(e2)}")
        else:
            logger.warning("Второй скрипт 'Дети' не вернул данных")
        
        return save_success1 or save_success2  # Успех, если хотя бы один скрипт вернул результаты
        
    except Exception as e:
        logger.error(f"Ошибка при обработке события 'Дети': {str(e)}")
        return False

def main():
    """Основная функция программы"""
    logger.info("Начало выполнения программы обработки жизненных событий")
    
    # Создаем директории, если они не существуют
    os.makedirs(SQL_SCRIPTS_DIR, exist_ok=True)
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    print("=" * 50)
    print("ПРОГРАММА ОБРАБОТКИ ЖИЗНЕННЫХ СОБЫТИЙ")
    print("=" * 50)
    
    try:
        print("\nОбработка события 'Рождение'...")
        birth_success = process_birth_event()
        print(f"Результат: {'Успешно' if birth_success else 'Ошибка'}")
        
        print("\nОбработка события 'Инвалидность'...")
        disability_success = process_disability_event()
        print(f"Результат: {'Успешно' if disability_success else 'Ошибка'}")
        
        print("\nОбработка события 'Беременность'...")
        pregnancy_success = process_pregnancy_event()
        print(f"Результат: {'Успешно' if pregnancy_success else 'Ошибка'}")
        
        print("\nОбработка события 'Дети'...")
        children_success = process_children_event()
        print(f"Результат: {'Успешно' if children_success else 'Ошибка'}")
    
    except Exception as e:
        logger.error(f"Ошибка при выполнении программы: {str(e)}")
        print(f"Произошла ошибка: {str(e)}")
    
    print("\nПрограмма завершена. Проверьте лог-файл для подробной информации.")
    logger.info("Программа завершена")

if __name__ == "__main__":
    main() 