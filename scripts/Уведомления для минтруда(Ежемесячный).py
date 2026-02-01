#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
import sys
import subprocess
import psycopg2
import logging
from datetime import datetime
import csv
from dateutil.relativedelta import relativedelta

# ===================== НАСТРОЙКИ (ЗАПОЛНИТЕ САМИ) =====================

# Пути к директориям
SQL_SCRIPTS_DIR = "C:/Users/AppData/Roaming/DBeaverData/workspace6/General/Scripts/Уведомления"    # Папка с SQL-скриптами
RESULTS_DIR = "C:/Users/Downloads/3 - Уведомления"                                                 # Папка для сохранения CSV
LOGS_DIR = "C:/Users/Downloads/3 - Уведомления/log"                                                # Папка для логов

# Имена SQL-скриптов (укажите точные имена файлов)
PVVS_SCRIPT_NAME = "1 - ежемесячный ПВВС.sql"
NOTIFICATION_SCRIPT1_NAME = "2 - уведомления ежемес.sql"
NOTIFICATION_SCRIPT2_NAME = "2.1 - уведомления ежемес.sql"

# Параметры подключения к БД ПВВС
PVVS_DB = {
    'dbname':  '',
    'user': '',
    'password': '',
    'host': '',
    'port': '5432'
}

# Параметры подключения к БД Уведомлений
NOTIFICATIONS_DB = {
    'dbname': '',
    'user': '',
    'password': '', 
    'host': '',
    'port': '5432'
}

# ===================== КОНЕЦ НАСТРОЕК =====================

# Словарь с названиями месяцев на русском
MONTH_NAMES = {
    1: 'январь',
    2: 'февраль',
    3: 'март',
    4: 'апрель',
    5: 'май',
    6: 'июнь',
    7: 'июль',
    8: 'август',
    9: 'сентябрь',
    10: 'октябрь',
    11: 'ноябрь',
    12: 'декабрь'
}

def get_month_name(date):
    """Возвращает название месяца на русском языке"""
    return MONTH_NAMES[date.month]

def get_prev_and_preprev_months():
    """Возвращает объекты datetime для предыдущего и пре-предыдущего месяцев"""
    current_date = datetime.now()
    prev_month = current_date - relativedelta(months=1)
    preprev_month = current_date - relativedelta(months=2)
    return preprev_month, prev_month

def read_sql_file(file_path):
    """Читает содержимое SQL-файла"""
    logger.info(f"Чтение SQL-файла: {file_path}")
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        logger.error(f"Ошибка при чтении SQL-файла {file_path}: {e}")
        raise

class ScriptExecutor:
    def __init__(self, pvvs_db_params, notifications_db_params):
        self.pvvs_db_params = pvvs_db_params
        self.notifications_db_params = notifications_db_params
        self.sql_scripts_dir = SQL_SCRIPTS_DIR
        self.results_dir = RESULTS_DIR
        self.logs_dir = LOGS_DIR
        self.pvvs_script = os.path.join(self.sql_scripts_dir, PVVS_SCRIPT_NAME)
        self.notification_script1 = os.path.join(self.sql_scripts_dir, NOTIFICATION_SCRIPT1_NAME)
        self.notification_script2 = os.path.join(self.sql_scripts_dir, NOTIFICATION_SCRIPT2_NAME)
        # Проверяем и создаем директории, если они не существуют
        for directory in [self.sql_scripts_dir, self.results_dir, self.logs_dir]:
            if not os.path.exists(directory):
                logger.info(f"Создание директории: {directory}")
                os.makedirs(directory)

    def connect_to_pvvs_db(self):
        """Создаёт соединение с базой данных ПВВС"""
        try:
            conn = psycopg2.connect(**self.pvvs_db_params)
            logger.info("Успешное подключение к базе данных ПВВС")
            return conn
        except Exception as e:
            logger.error(f"Ошибка подключения к базе данных ПВВС: {e}")
            raise

    def connect_to_notifications_db(self):
        """Создаёт соединение с базой данных Уведомления"""
        try:
            conn = psycopg2.connect(**self.notifications_db_params)
            logger.info("Успешное подключение к базе данных Уведомления")
            return conn
        except Exception as e:
            logger.error(f"Ошибка подключения к базе данных Уведомления: {e}")
            raise

    def execute_pvvs_script(self):
        """Выполняет скрипт на подсистеме ПВВС (без возврата результата)"""
        logger.info("Запуск скрипта ПВВС для наполнения данных...")
        try:
            # Проверяем существование SQL-файла
            if not os.path.exists(self.pvvs_script):
                logger.error(f"SQL-файл не найден: {self.pvvs_script}")
                return False
                
            # Читаем SQL-запрос из файла
            sql_query = read_sql_file(self.pvvs_script)
            
            # Подключаемся к базе данных ПВВС
            conn = self.connect_to_pvvs_db()
            cursor = conn.cursor()
            
            # Выполняем SQL-запрос
            cursor.execute(sql_query)
            
            conn.commit()
            cursor.close()
            conn.close()
            
            logger.info("Скрипт ПВВС успешно выполнен")
            return True
        except Exception as e:
            logger.error(f"Ошибка при выполнении скрипта ПВВС: {e}")
            return False
    
    def execute_notification_scripts(self):
        """Выполняет два скрипта на подсистеме уведомления и возвращает их результаты"""
        results = []
        
        logger.info("Запуск скриптов подсистемы уведомления...")
        try:
            # Проверяем существование SQL-файлов
            if not os.path.exists(self.notification_script1):
                logger.error(f"SQL-файл не найден: {self.notification_script1}")
                return None
                
            if not os.path.exists(self.notification_script2):
                logger.error(f"SQL-файл не найден: {self.notification_script2}")
                return None
            
            # Получаем объекты datetime для предыдущего и пре-предыдущего месяцев
            preprev_month, prev_month = get_prev_and_preprev_months()
            
            # Подключаемся к базе данных Уведомления
            conn = self.connect_to_notifications_db()
            cursor = conn.cursor()
            
            # Выполнение первого скрипта уведомлений (пре-предыдущий месяц)
            logger.info(f"Выполнение первого скрипта уведомлений для месяца: {get_month_name(preprev_month)} {preprev_month.year}...")
            sql_query1 = read_sql_file(self.notification_script1)
            cursor.execute(sql_query1)
            
            # Получаем результаты в виде словарей
            columns1 = [desc[0] for desc in cursor.description]
            result1 = [dict(zip(columns1, row)) for row in cursor.fetchall()]
            
            # Преобразуем пустые строки в NULL
            for row in result1:
                for key, value in row.items():
                    if value == "":
                        row[key] = "NULL"
            
            logger.info(f"Результат первого скрипта: {len(result1)} записей")
            results.append(result1)
            
            # Сохраняем результат первого скрипта (пре-предыдущий месяц) в CSV
            preprev_month_name = get_month_name(preprev_month)
            preprev_month_file = os.path.join(self.results_dir, f'{preprev_month_name}.csv')
            
            with open(preprev_month_file, 'w', encoding='utf-8', newline='') as f:
                if result1:
                    writer = csv.DictWriter(f, fieldnames=result1[0].keys(), quoting=csv.QUOTE_ALL)
                    writer.writeheader()
                    writer.writerows(result1)
                else:
                    writer = csv.writer(f, quoting=csv.QUOTE_ALL)
                    writer.writerow(["Нет данных"])
            
            logger.info(f"Результаты пре-предыдущего месяца ({preprev_month_name}) сохранены в файл: {preprev_month_file}")
            
            # Выполнение второго скрипта уведомлений (предыдущий месяц)
            logger.info(f"Выполнение второго скрипта уведомлений для месяца: {get_month_name(prev_month)} {prev_month.year}...")
            sql_query2 = read_sql_file(self.notification_script2)
            cursor.execute(sql_query2)
            
            # Получаем результаты в виде словарей
            columns2 = [desc[0] for desc in cursor.description]
            result2 = [dict(zip(columns2, row)) for row in cursor.fetchall()]
            
            # Преобразуем пустые строки в NULL
            for row in result2:
                for key, value in row.items():
                    if value == "":
                        row[key] = "NULL"
            
            logger.info(f"Результат второго скрипта: {len(result2)} записей")
            results.append(result2)
            
            # Сохраняем результат второго скрипта (предыдущий месяц) в CSV
            prev_month_name = get_month_name(prev_month)
            prev_month_file = os.path.join(self.results_dir, f'{prev_month_name}.csv')
            
            with open(prev_month_file, 'w', encoding='utf-8', newline='') as f:
                if result2:
                    writer = csv.DictWriter(f, fieldnames=result2[0].keys(), quoting=csv.QUOTE_ALL)
                    writer.writeheader()
                    writer.writerows(result2)
                else:
                    writer = csv.writer(f, quoting=csv.QUOTE_ALL)
                    writer.writerow(["Нет данных"])
            
            logger.info(f"Результаты предыдущего месяца ({prev_month_name}) сохранены в файл: {prev_month_file}")
            
            cursor.close()
            conn.close()
            
            return results
        except Exception as e:
            logger.error(f"Ошибка при выполнении скриптов уведомлений: {e}")
            return None

def setup_logging(log_dir):
    """Настраивает логирование"""
    # Создаем директорию логов, если она не существует
    if not os.path.exists(log_dir):
        os.makedirs(log_dir)
    
    log_file = os.path.join(log_dir, f'notty_month_log_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log')
    
    # Настройка логирования
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file, encoding='utf-8'),
            logging.StreamHandler()
        ]
    )
    
    return logging.getLogger('Notty_month')

def main():
    print("Запуск программы Notty_month")
    print(f"Проверьте настройки в начале файла!")
    
    try:
        # Настраиваем логирование
        global logger
        logger = setup_logging(LOGS_DIR)
        
        logger.info("Запуск процесса Notty_month")
        
        # Проверка наличия директорий и файлов
        for dir_path in [SQL_SCRIPTS_DIR, RESULTS_DIR, LOGS_DIR]:
            if not os.path.exists(dir_path):
                logger.error(f"Директория не найдена: {dir_path}")
                print(f"Ошибка: директория {dir_path} не существует.")
                return False
        
        # Проверка наличия SQL-файлов
        sql_files = {
            PVVS_SCRIPT_NAME: os.path.join(SQL_SCRIPTS_DIR, PVVS_SCRIPT_NAME),
            NOTIFICATION_SCRIPT1_NAME: os.path.join(SQL_SCRIPTS_DIR, NOTIFICATION_SCRIPT1_NAME),
            NOTIFICATION_SCRIPT2_NAME: os.path.join(SQL_SCRIPTS_DIR, NOTIFICATION_SCRIPT2_NAME)
        }
        
        for name, path in sql_files.items():
            if not os.path.exists(path):
                logger.error(f"SQL-файл не найден: {path}")
                print(f"Ошибка: SQL-файл {name} не найден в директории {SQL_SCRIPTS_DIR}")
                print("Убедитесь, что SQL файлы имеют правильные имена и расположены в указанной директории.")
                return False
        
        executor = ScriptExecutor(PVVS_DB, NOTIFICATIONS_DB)
        
        # Шаг 1: Выполнение скрипта ПВВС для наполнения данных
        pvvs_success = executor.execute_pvvs_script()
        
        if not pvvs_success:
            logger.error("Прерывание процесса из-за ошибки в скрипте ПВВС")
            return False
        
        # Шаг 2: Выполнение скриптов подсистемы уведомления
        notification_results = executor.execute_notification_scripts()
        
        if notification_results:
            logger.info("Процесс Notty_month успешно завершен")
            print(f"Результаты сохранены в директории: {RESULTS_DIR}")
            return notification_results
        else:
            logger.error("Не удалось получить результаты от скриптов уведомлений")
            return False
        
    except Exception as e:
        # В случае ошибки при настройке логирования
        if 'logger' not in globals():
            print(f"Произошла ошибка до инициализации логгера: {e}")
        else:
            logger.error(f"Произошла неожиданная ошибка: {e}")
        return False

if __name__ == "__main__":
    result = main()
    if result:
        print(f"Программа успешно завершена!")
        sys.exit(0)
    else:
        print("Программа завершена с ошибкой")
        sys.exit(1)
