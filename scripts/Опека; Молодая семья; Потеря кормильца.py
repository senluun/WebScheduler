import os
import csv
import logging
import pandas as pd
import psycopg2
import re
from datetime import datetime

# Директории для логов
LOG_DIR = 'C:/Users/Downloads/1 - ЖС/Логи'
LOG_FILE = os.path.join(LOG_DIR, 'ls_connect.log')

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
logger = logging.getLogger('LS_Connect')

# Директории для скриптов и результатов
SQL_SCRIPTS_DIR = 'C:/Users/AppData/Roaming/DBeaverData/workspace6/General/Scripts/ЖС/Auto'
CSV_OUTPUT_DIR = 'C:/Users/Downloads/1 - ЖС'

# Создаем директорию для CSV файлов, если она не существует
os.makedirs(CSV_OUTPUT_DIR, exist_ok=True)

# Конфигурация подключения к базам данных
SPG_DB_CONFIG = {
    "host": "",
    "port": "5432",
    "database": "",
    "user": "",
    "password": ""
}

POZ_DB_CONFIG = {
    "host": "",
    "port": "5432",
    "database": "",
    "user": "",
    "password": ""
}

ZAGS_DB_CONFIG = {
    "host": "",
    "port": "5432",
    "database": "",
    "user": "",
    "password": ""
}

# Пути к SQL скриптам
OPEKA_SCRIPTS = {
    "script1": {
        "path": os.path.join(SQL_SCRIPTS_DIR, "1 - ЖС Опека.sql"),
        "db_config": SPG_DB_CONFIG,
        "name": "Опека Скрипт 1 (СПГ)"
    },
    "script2": {
        "path": os.path.join(SQL_SCRIPTS_DIR, "2 - ЖС ОПЕКА(ПОЗ).sql"),
        "db_config": POZ_DB_CONFIG,
        "name": "Опека Скрипт 2 (ПОЗ)"
    },
    "script3": {
        "path": os.path.join(SQL_SCRIPTS_DIR, "3 - ЖС Опека.sql"),
        "db_config": SPG_DB_CONFIG,
        "name": "Опека Скрипт 3 (СПГ)"
    }
}

YOUNG_FAMILY_SCRIPTS = {
    "script1": {
        "path": os.path.join(SQL_SCRIPTS_DIR, "1 - ЖС Создание молодой семьи.sql"),
        "db_config": SPG_DB_CONFIG,
        "name": "Молодая семья Скрипт 1 (СПГ)"
    },
    "script2": {
        "path": os.path.join(SQL_SCRIPTS_DIR, "2 - ЖС Создание молодой семьи(ПОЗ).sql"),
        "db_config": POZ_DB_CONFIG,
        "name": "Молодая семья Скрипт 2 (ПОЗ)"
    },
    "script3": {
        "path": os.path.join(SQL_SCRIPTS_DIR, "3 - ЖС Создание молодой семьи.sql"),
        "db_config": SPG_DB_CONFIG,
        "name": "Молодая семья Скрипт 3 (СПГ)"
    }
}

LOST_BREADWINNER_SCRIPTS = {
    "script1": {
        "path": os.path.join(SQL_SCRIPTS_DIR, "1.1 - ЖС Потеря кормильца(ЗАГС).sql"),
        "db_config": ZAGS_DB_CONFIG,
        "name": "Потеря кормильца Скрипт 1 (ЗАГС)"
    },
    "script2": {
        "path": os.path.join(SQL_SCRIPTS_DIR, "1.2 - ЖС Потеря кормильца.sql"),
        "db_config": SPG_DB_CONFIG,
        "name": "Потеря кормильца Скрипт 2 (СПГ)"
    },
    "script3": {
        "path": os.path.join(SQL_SCRIPTS_DIR, "2 - ЖС потеря кормильца(ПОЗ).sql"),
        "db_config": POZ_DB_CONFIG,
        "name": "Потеря кормильца Скрипт 3 (ПОЗ)"
    },
    "script4": {
        "path": os.path.join(SQL_SCRIPTS_DIR, "3 - ЖС Потеря кормильца.sql"),
        "db_config": SPG_DB_CONFIG,
        "name": "Потеря кормильца Скрипт 4 (СПГ)"
    }
}

def execute_sql_query(script_config):
    """Выполнение SQL-запроса и возвращение результата"""
    try:
        logger.info(f"Выполнение скрипта: {script_config['name']}")
        
        # Проверяем наличие файла SQL-скрипта
        if not os.path.exists(script_config["path"]):
            raise FileNotFoundError(f"SQL файл не найден: {script_config['path']}")
        
        # Подключение к базе данных
        conn = psycopg2.connect(**script_config["db_config"])
        cursor = conn.cursor()
        
        # Чтение SQL-скрипта
        with open(script_config["path"], 'r', encoding='utf-8') as file:
            sql = file.read().replace('\r\n', '\n').strip()
        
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
        logger.error(f"Ошибка в скрипте {script_config['name']}: {str(e)}")
        return pd.DataFrame()
    finally:
        if 'conn' in locals():
            cursor.close()
            conn.close()

def format_snils_list(df, column_name="person_snils"):
    """Форматирование списка СНИЛС в строку для вставки в SQL запрос"""
    if df.empty:
        logger.warning("Получен пустой DataFrame для форматирования СНИЛС")
        return "()"  # Возвращаем пустые скобки вместо (NULL)
    
    # Убеждаемся, что колонка существует
    if column_name not in df.columns:
        logger.warning(f"Колонка {column_name} не найдена в DataFrame")
        # Пытаемся найти колонку по другому имени
        potential_columns = [col for col in df.columns if "snils" in col.lower()]
        if potential_columns:
            column_name = potential_columns[0]
            logger.info(f"Используем колонку {column_name} вместо запрошенной")
        else:
            logger.error("Не найдено подходящей колонки для СНИЛС")
            return "()"  # Возвращаем пустые скобки вместо (NULL)
    
    # Форматируем список СНИЛС в строку
    snils_list = df[column_name].dropna().astype(str).unique()
    
    # По умолчанию всегда используем кавычки для СНИЛС,
    # так как в большинстве случаев СНИЛС хранится как текст (character varying)
    formatted_snils_list = []
    for snils in snils_list:
        # Очищаем СНИЛС от нечисловых символов
        clean_snils = ''.join(c for c in snils if c.isdigit())
        
        # Всегда используем одинарные кавычки для СНИЛС,
        # чтобы избежать ошибок несоответствия типов
        escaped_snils = clean_snils.replace("'", "''")
        formatted_snils_list.append(f"'{escaped_snils}'")
    
    formatted_snils = ", ".join(formatted_snils_list)
    
    if not formatted_snils:
        logger.warning("После обработки список СНИЛС оказался пустым")
        return "()"  # Возвращаем пустые скобки вместо (NULL)
    
    return f"({formatted_snils})"

def modify_sql_with_snils(sql_path, snils_string, replace_pattern):
    """Модифицирует SQL файл, вставляя список СНИЛС в указанный паттерн"""
    try:
        # Нормализуем путь к SQL файлу
        sql_path = os.path.normpath(sql_path)
        
        # Проверяем наличие файла
        if not os.path.exists(sql_path):
            logger.error(f"SQL файл не найден: {sql_path}")
            return False
            
        # Проверяем, не пуст ли список СНИЛС
        if snils_string == "(NULL)" or not snils_string:
            logger.info(f"Список СНИЛС пуст, заменяем PLACEHOLDER на пустую строку")
            # Устанавливаем пустую строку для замены вместо (NULL)
            snils_string = "('')"
        
        # Чтение исходного SQL файла
        with open(sql_path, 'r', encoding='utf-8') as file:
            sql_content = file.read()
        
        # Логирование для отладки
        filename = os.path.basename(sql_path)
        logger.info(f"Анализ файла {filename} для вставки СНИЛС")
        logger.info(f"Исходный шаблон для поиска: {replace_pattern}")
        logger.info(f"Значение для замены: {snils_string}")
        
        # Проверяем наличие паттерна в файле
        if replace_pattern not in sql_content:
            logger.warning(f"Паттерн '{replace_pattern}' не найден в файле {sql_path}")
            # Расширенный список возможных паттернов
            possible_patterns = [
                # Варианты с "in" в нижнем регистре
                "eas_young_family.person_snils in (PLACEHOLDER)",
                "person_snils in (PLACEHOLDER)",
                "guardian_snils in (PLACEHOLDER)",
                "eas_lost_bread_person.person_snils in (PLACEHOLDER)",
                # Варианты с "IN" в верхнем регистре
                "eas_young_family.person_snils IN (PLACEHOLDER)",
                "person_snils IN (PLACEHOLDER)",
                "guardian_snils IN (PLACEHOLDER)",
                "eas_lost_bread_person.person_snils IN (PLACEHOLDER)",
                # Варианты без префикса таблицы
                "person_snils in (PLACEHOLDER)",
                "PERSON_SNILS in (PLACEHOLDER)",
                "PERSON_SNILS IN (PLACEHOLDER)",
                # Дополнительные варианты с пробелами
                "person_snils  in  (PLACEHOLDER)",
                "person_snils  IN  (PLACEHOLDER)",
                # Варианты с другими полями
                "recipient_snils in (PLACEHOLDER)",
                "recipient_snils IN (PLACEHOLDER)",
                # Поиск любого шаблона с PLACEHOLDER
                "(PLACEHOLDER)"
            ]
            
            # Поиск по части паттерна (более гибкий подход)
            found_pattern = None
            for pattern in possible_patterns:
                if pattern in sql_content:
                    found_pattern = pattern
                    logger.info(f"Найден альтернативный паттерн '{pattern}' вместо '{replace_pattern}'")
                    break
            
            # Если не найден конкретный шаблон, ищем любой текст с (PLACEHOLDER)
            if not found_pattern:
                # Попытка найти с помощью регулярного выражения
                placeholder_regex = r'([a-zA-Z0-9_.]+\s+(?:in|IN)\s+\(PLACEHOLDER\))'
                match = re.search(placeholder_regex, sql_content)
                if match:
                    found_pattern = match.group(1)
                    logger.info(f"Найден паттерн с помощью регулярного выражения: '{found_pattern}'")
                else:
                    # Последняя попытка - найти просто (PLACEHOLDER)
                    if "(PLACEHOLDER)" in sql_content:
                        # Находим строку, содержащую (PLACEHOLDER)
                        lines = sql_content.split('\n')
                        for line in lines:
                            if "(PLACEHOLDER)" in line:
                                line_content = line.strip()
                                logger.info(f"Найдена строка с (PLACEHOLDER): {line_content}")
                                # Пытаемся извлечь паттерн из строки
                                parts = line_content.split("(PLACEHOLDER)")
                                if len(parts) == 2:
                                    # Ищем границу условия перед (PLACEHOLDER)
                                    left_part = parts[0].strip()
                                    words = left_part.split()
                                    if words and words[-1].lower() in ["in", "= any"]:
                                        # Восстанавливаем паттерн
                                        found_pattern = f"{left_part}(PLACEHOLDER){parts[1]}"
                                        logger.info(f"Извлечен паттерн: {found_pattern}")
                                        break
            
            if found_pattern:
                replace_pattern = found_pattern
            else:
                logger.error(f"Ни один из известных паттернов не найден в файле {sql_path}")
                logger.info(f"Вывод первых 500 символов файла для отладки: {sql_content[:500]}")
                return False
        
        # Проверяем, используется ли PLACEHOLDER как литерал в SQL
        # (если да, нужно его заменить на строку точного размера)
        placeholder_as_literal = False
        if "'PLACEHOLDER'" in sql_content or '"PLACEHOLDER"' in sql_content:
            placeholder_as_literal = True
            logger.info(f"PLACEHOLDER используется как литерал в SQL!")
        
        # Дополнительно ищем PLACEHOLDER в окружении других символов (не как отдельное слово)
        placeholder_is_part_of_word = re.search(r'[a-zA-Z0-9_](PLACEHOLDER)|PLACEHOLDER[a-zA-Z0-9_]', sql_content) is not None
        if placeholder_is_part_of_word:
            logger.warning(f"PLACEHOLDER является частью другого слова! Будьте осторожны при замене.")
        
        # Пытаемся определить, какой тип данных используется для СНИЛС в запросе
        # Ищем, используются ли в запросе СНИЛС с кавычками или без
        
        # Шаблон для поиска определения типа поля, например: 
        # guardian_snils character varying или person_snils VARCHAR
        type_pattern = r'(?:guardian|person|recipient)_snils\s+(?:character\s+varying|varchar|text)'
        field_is_text = re.search(type_pattern, sql_content, re.IGNORECASE)
        
        # Ищем примеры использования СНИЛС в SQL файле
        # Пример поиска строк в формате: "12345678901"
        double_quotes_pattern = r'"[0-9]{11}"'
        # Пример поиска строк в формате: '12345678901'
        single_quotes_pattern = r"'[0-9]{11}'"
        # Пример поиска чисел: 12345678901
        no_quotes_pattern = r'(?<!["\'])[0-9]{11}(?!["\'])'
        
        # Флаг, который определяет, нужно ли форматировать СНИЛС как строки
        format_as_string = True
        
        # Проверяем, не является ли snils_string пустой строкой для IN () - в этом случае
        # особая обработка не требуется, мы просто заменим PLACEHOLDER на пустые скобки
        is_empty_snils = snils_string == "()" or snils_string == "('')"
        
        # Если список СНИЛС не пуст, выполняем стандартное форматирование
        if not is_empty_snils:
            # Если мы нашли явное определение типа как текст или примеры СНИЛС в кавычках,
            # то форматируем как строки
            if field_is_text or re.search(double_quotes_pattern, sql_content) or re.search(single_quotes_pattern, sql_content):
                logger.info("В SQL файле СНИЛС используется как строка, применяем форматирование с кавычками")
                format_as_string = True
            # Если мы нашли примеры СНИЛС без кавычек и нет явного определения типа как текст,
            # то форматируем как числа
            elif re.search(no_quotes_pattern, sql_content) and not field_is_text:
                logger.info("В SQL файле СНИЛС используется как число, применяем форматирование без кавычек")
                format_as_string = False
            else:
                logger.info("Не удалось определить формат СНИЛС в SQL файле, используем формат с кавычками")
                format_as_string = True
            
            # Если нужно форматировать СНИЛС как строки, но они еще не отформатированы так,
            # выполняем форматирование
            if format_as_string and not (snils_string.find("'") != -1 or snils_string.find("\"") != -1):
                logger.info("Преобразуем СНИЛС в формат строк с одинарными кавычками")
                snils_values = snils_string.strip("()").split(", ")
                formatted_values = []
                for val in snils_values:
                    # Удаляем все кавычки и преобразуем в строку с одинарными кавычками
                    clean_val = val.strip("'\"")
                    formatted_values.append(f"'{clean_val}'")
                snils_string = "(" + ", ".join(formatted_values) + ")"
            # Если нужно форматировать СНИЛС как числа, но они отформатированы как строки,
            # удаляем кавычки
            elif not format_as_string and (snils_string.find("'") != -1 or snils_string.find("\"") != -1):
                logger.info("Преобразуем СНИЛС в формат чисел без кавычек")
                snils_values = snils_string.strip("()").split(", ")
                formatted_values = []
                for val in snils_values:
                    # Удаляем все кавычки
                    clean_val = val.strip("'\"")
                    formatted_values.append(clean_val)
                snils_string = "(" + ", ".join(formatted_values) + ")"
        
        # Выделяем часть паттерна до (PLACEHOLDER) и после для корректной замены
        pattern_parts = replace_pattern.split("(PLACEHOLDER)")
        
        if len(pattern_parts) != 2:
            logger.error(f"Некорректный формат паттерна: {replace_pattern}")
            return False
        
        pattern_prefix = pattern_parts[0]
        pattern_suffix = pattern_parts[1]
        
        # Для пустых списков СНИЛС создаем специальную замену
        # Оператор IN с пустым списком всегда вернет FALSE
        # В некоторых базах данных IN () вызовет ошибку синтаксиса
        if is_empty_snils:
            logger.info("Список СНИЛС пуст, создаем специальную замену для условия IN")
            
            # Варианты замены для пустого списка:
            # 1. Для PostgreSQL: заменяем "field IN (PLACEHOLDER)" на "false"
            # 2. Для других СУБД: заменяем на поле сравнивается с NULL (всегда false)
            
            # Проверяем, содержит ли шаблон строку IN или in
            if " IN " in replace_pattern or " in " in replace_pattern:
                # Извлекаем имя поля из шаблона
                field_name = pattern_prefix.strip()
                # Создаем условие, которое всегда будет FALSE
                replacement = "false"  # PostgreSQL поддерживает ключевое слово false
                logger.info(f"Заменяем '{replace_pattern}' на '{replacement}'")
            else:
                # Если это не IN условие, просто заменяем на пустые скобки
                replacement = pattern_prefix + "()" + pattern_suffix
                logger.info(f"Заменяем '{replace_pattern}' на '{replacement}'")
        else:
            # Стандартная замена для непустого списка
            replacement = pattern_prefix + snils_string + pattern_suffix
        
        # Проверяем, есть ли в SQL запросе явное использование идентификатора PLACEHOLDER
        if re.search(r'\bPLACEHOLDER\b', sql_content):
            logger.warning("В SQL запросе найдено прямое использование идентификатора PLACEHOLDER!")
            logger.info("Добавляем экранирование для корректной замены")
            
            # Заменяем только во фразе с IN (PLACEHOLDER)
            # Создаем более точную замену с учетом контекста
            context_pattern = r'(\b(?:in|IN)\s*\(PLACEHOLDER\))'
            if re.search(context_pattern, sql_content):
                if is_empty_snils:
                    # Для пустого списка заменяем на FALSE
                    logger.info(f"Найдено выражение IN (PLACEHOLDER), заменяем его на FALSE (пустой список)")
                    modified_sql = re.sub(context_pattern, "FALSE", sql_content, flags=re.IGNORECASE)
                else:
                    # Для непустого списка используем стандартную замену
                    logger.info(f"Найдено выражение IN (PLACEHOLDER), заменяем его на {snils_string}")
                    modified_sql = re.sub(context_pattern, f"IN {snils_string}", sql_content, flags=re.IGNORECASE)
            else:
                # Если не нашли IN (PLACEHOLDER), просто заменяем (PLACEHOLDER) на список СНИЛС
                if is_empty_snils:
                    # Для пустого списка используем пустые скобки
                    modified_sql = sql_content.replace("(PLACEHOLDER)", "()")
                else:
                    # Для непустого списка используем значение СНИЛС
                    modified_sql = sql_content.replace("(PLACEHOLDER)", snils_string)
        else:
            # Использование регулярного выражения для замены
            modified_sql = re.sub(re.escape(replace_pattern), replacement, sql_content)
        
        # Проверяем, что замена произошла
        if modified_sql == sql_content:
            logger.warning(f"Замена не произошла! Шаблон не найден: {replace_pattern}")
            logger.info(f"Пробуем альтернативный метод замены...")
            
            # Прямая замена (PLACEHOLDER) на список СНИЛС или пустые скобки
            if is_empty_snils:
                modified_sql = sql_content.replace("(PLACEHOLDER)", "()")
            else:
                modified_sql = sql_content.replace("(PLACEHOLDER)", snils_string)
            
            if modified_sql == sql_content:
                logger.error("Не удалось выполнить замену даже прямым методом!")
                return False
            else:
                logger.info("Замена выполнена прямым методом.")
        else:
            logger.info(f"Замена успешно выполнена с использованием шаблона: {replace_pattern}")
        
        # Создаем временный файл с модифицированным SQL
        temp_dir = os.path.dirname(sql_path)
        temp_filename = f"{os.path.basename(sql_path)}.temp"
        temp_sql_path = os.path.join(temp_dir, temp_filename)
        
        with open(temp_sql_path, 'w', encoding='utf-8') as file:
            file.write(modified_sql)
        
        logger.info(f"Создан временный файл с модифицированным SQL: {temp_sql_path}")
        
        # Возвращаем путь к временному файлу
        return temp_sql_path
    
    except Exception as e:
        logger.error(f"Ошибка при модификации SQL файла: {str(e)}")
        return False

def save_results_to_csv(df, filename):
    """Сохранение результатов в CSV файл"""
    if df.empty:
        logger.warning(f"Нет данных для сохранения в {filename}")
        return False
    
    try:
        # Путь для сохранения CSV файла
        csv_path = os.path.join(CSV_OUTPUT_DIR, f"{filename}.csv")
        
        # Обработка данных для CSV
        processed_df = df.copy()
        processed_df = processed_df.where(pd.notnull(processed_df), None)
        
        # Удаляем пустые символы в конце каждой строки
        for column in processed_df.columns:
            if processed_df[column].dtype == 'object':
                processed_df[column] = processed_df[column].apply(
                    lambda x: x.strip() if isinstance(x, str) else x
                )
        
        # Сохраняем в CSV
        processed_df.to_csv(
            csv_path,
            index=False,
            encoding='utf-8',
            quoting=csv.QUOTE_NONNUMERIC,
            escapechar='\\',
            doublequote=True,
            sep=',',
            na_rep=None
        )
        
        logger.info(f"Результаты сохранены в {csv_path}")
        return True
    
    except Exception as e:
        logger.error(f"Ошибка при сохранении результатов в CSV: {str(e)}")
        return False

def process_opeka():
    """Обработка скриптов для категории 'Опека'"""
    logger.info("Начало обработки категории 'Опека'")
    
    # Выполнение первого скрипта (результат не нужен)
    logger.info("Выполнение первого скрипта Опеки (СПГ)")
    execute_sql_query(OPEKA_SCRIPTS["script1"])
    
    # Выполнение второго скрипта (получение ID из ПОЗ)
    logger.info("Выполнение второго скрипта Опеки (ПОЗ) для получения ID")
    poz_results = execute_sql_query(OPEKA_SCRIPTS["script2"])
    
    if poz_results.empty:
        logger.warning("Не получены ID из ПОЗ для Опеки. Пропускаем модификацию третьего скрипта.")
        # Выполняем третий скрипт без модификации
        logger.info("Выполнение третьего скрипта Опеки (СПГ) без подстановки ID")
        results = execute_sql_query(OPEKA_SCRIPTS["script3"])
    else:
        # Форматирование списка СНИЛС
        snils_string = format_snils_list(poz_results)
        logger.info(f"Сформирован список СНИЛС для Опеки: {snils_string}")
        
        # Модификация третьего SQL файла
        temp_sql_path = modify_sql_with_snils(
            OPEKA_SCRIPTS["script3"]["path"],
            snils_string,
            "guardian_snils in (PLACEHOLDER)"
        )
        
        if not temp_sql_path:
            logger.error("Не удалось модифицировать SQL файл для Опеки")
            return False
        
        # Создаем временный конфиг для третьего скрипта
        script3_config = OPEKA_SCRIPTS["script3"].copy()
        # Если temp_sql_path совпадает с оригинальным, не меняем путь
        if temp_sql_path != OPEKA_SCRIPTS["script3"]["path"]:
            script3_config["path"] = temp_sql_path
        
        # Выполнение модифицированного третьего скрипта
        logger.info("Выполнение третьего скрипта Опеки (СПГ) с подставленными ID")
        results = execute_sql_query(script3_config)
        
        # Удаление временного файла если он был создан
        if temp_sql_path != OPEKA_SCRIPTS["script3"]["path"] and os.path.exists(temp_sql_path):
            try:
                os.remove(temp_sql_path)
                logger.info(f"Удален временный файл: {temp_sql_path}")
            except Exception as e:
                logger.warning(f"Не удалось удалить временный файл {temp_sql_path}: {str(e)}")
    
    # Сохранение результатов
    save_success = save_results_to_csv(results, "opeka")
    
    return save_success

def process_young_family():
    """Обработка скриптов для категории 'Молодая семья'"""
    logger.info("Начало обработки категории 'Молодая семья'")
    
    # Выполнение первого скрипта (результат не нужен)
    logger.info("Выполнение первого скрипта Молодой семьи (СПГ)")
    execute_sql_query(YOUNG_FAMILY_SCRIPTS["script1"])
    
    # Выполнение второго скрипта (получение ID из ПОЗ)
    logger.info("Выполнение второго скрипта Молодой семьи (ПОЗ) для получения ID")
    poz_results = execute_sql_query(YOUNG_FAMILY_SCRIPTS["script2"])
    
    if poz_results.empty:
        logger.warning("Не получены ID из ПОЗ для Молодой семьи. Пропускаем модификацию третьего скрипта.")
        # Выполняем третий скрипт без модификации
        logger.info("Выполнение третьего скрипта Молодой семьи (СПГ) без подстановки ID")
        results = execute_sql_query(YOUNG_FAMILY_SCRIPTS["script3"])
    else:
        # Форматирование списка СНИЛС
        snils_string = format_snils_list(poz_results)
        logger.info(f"Сформирован список СНИЛС для Молодой семьи: {snils_string}")
        
        # Пробуем разные шаблоны поиска для вставки СНИЛС
        temp_sql_path = None
        # Попытка 1: стандартный шаблон
        temp_sql_path = modify_sql_with_snils(
            YOUNG_FAMILY_SCRIPTS["script3"]["path"],
            snils_string,
            "eas_young_family.person_snils in (PLACEHOLDER)"
        )
        
        # Попытка 2: если не сработало, попробуем другой шаблон
        if not temp_sql_path:
            logger.warning("Первый шаблон не сработал, пробуем альтернативный шаблон для Молодой семьи")
            temp_sql_path = modify_sql_with_snils(
                YOUNG_FAMILY_SCRIPTS["script3"]["path"],
                snils_string,
                "person_snils in (PLACEHOLDER)"
            )
        
        if not temp_sql_path:
            logger.error("Не удалось модифицировать SQL файл для Молодой семьи")
            return False
        
        # Создаем временный конфиг для третьего скрипта
        script3_config = YOUNG_FAMILY_SCRIPTS["script3"].copy()
        # Если temp_sql_path совпадает с оригинальным, не меняем путь
        if temp_sql_path != YOUNG_FAMILY_SCRIPTS["script3"]["path"]:
            script3_config["path"] = temp_sql_path
        
        # Выполнение модифицированного третьего скрипта
        logger.info("Выполнение третьего скрипта Молодой семьи (СПГ) с подставленными ID")
        results = execute_sql_query(script3_config)
        
        # Удаление временного файла если он был создан
        if temp_sql_path != YOUNG_FAMILY_SCRIPTS["script3"]["path"] and os.path.exists(temp_sql_path):
            try:
                os.remove(temp_sql_path)
                logger.info(f"Удален временный файл: {temp_sql_path}")
            except Exception as e:
                logger.warning(f"Не удалось удалить временный файл {temp_sql_path}: {str(e)}")
    
    # Сохранение результатов
    save_success = save_results_to_csv(results, "yungfamily")
    
    return save_success

def process_lost_breadwinner():
    """Обработка скриптов для категории 'Потеря кормильца'"""
    logger.info("Начало обработки категории 'Потеря кормильца'")
    
    # Выполнение первого скрипта (ЗАГС, результат не нужен)
    logger.info("Выполнение первого скрипта Потери кормильца (ЗАГС)")
    execute_sql_query(LOST_BREADWINNER_SCRIPTS["script1"])
    
    # Выполнение второго скрипта (СПГ)
    logger.info("Выполнение второго скрипта Потери кормильца (СПГ)")
    execute_sql_query(LOST_BREADWINNER_SCRIPTS["script2"])
    
    # Выполнение третьего скрипта (получение ID из ПОЗ)
    logger.info("Выполнение третьего скрипта Потери кормильца (ПОЗ) для получения ID")
    poz_results = execute_sql_query(LOST_BREADWINNER_SCRIPTS["script3"])
    
    if poz_results.empty:
        logger.warning("Не получены ID из ПОЗ для Потери кормильца. Пропускаем модификацию четвертого скрипта.")
        # Выполняем четвертый скрипт без модификации
        logger.info("Выполнение четвертого скрипта Потери кормильца (СПГ) без подстановки ID")
        results = execute_sql_query(LOST_BREADWINNER_SCRIPTS["script4"])
    else:
        # Форматирование списка СНИЛС
        snils_string = format_snils_list(poz_results)
        logger.info(f"Сформирован список СНИЛС для Потери кормильца: {snils_string}")
        
        # Модификация четвертого SQL файла
        # Пробуем разные шаблоны поиска для вставки СНИЛС
        temp_sql_path = None
        
        # Попытка 1: стандартный шаблон
        temp_sql_path = modify_sql_with_snils(
            LOST_BREADWINNER_SCRIPTS["script4"]["path"],
            snils_string,
            "eas_lost_bread_person.person_snils in (PLACEHOLDER)"
        )
        
        # Попытка 2: шаблон с IN в верхнем регистре
        if not temp_sql_path:
            logger.warning("Пробуем шаблон с IN в верхнем регистре для Потери кормильца")
            temp_sql_path = modify_sql_with_snils(
                LOST_BREADWINNER_SCRIPTS["script4"]["path"],
                snils_string,
                "eas_lost_bread_person.person_snils IN (PLACEHOLDER)"
            )
        
        # Попытка 3: упрощенный шаблон без префикса таблицы
        if not temp_sql_path:
            logger.warning("Пробуем упрощенный шаблон без префикса таблицы для Потери кормильца")
            temp_sql_path = modify_sql_with_snils(
                LOST_BREADWINNER_SCRIPTS["script4"]["path"],
                snils_string,
                "person_snils in (PLACEHOLDER)"
            )
        
        if not temp_sql_path:
            logger.error("Не удалось модифицировать SQL файл для Потери кормильца")
            return False
        
        # Создаем временный конфиг для четвертого скрипта
        script4_config = LOST_BREADWINNER_SCRIPTS["script4"].copy()
        # Если temp_sql_path совпадает с оригинальным, не меняем путь
        if temp_sql_path != LOST_BREADWINNER_SCRIPTS["script4"]["path"]:
            script4_config["path"] = temp_sql_path
        
        # Выполнение модифицированного четвертого скрипта
        logger.info("Выполнение четвертого скрипта Потери кормильца (СПГ) с подставленными ID")
        results = execute_sql_query(script4_config)
        
        # Удаление временного файла если он был создан
        if temp_sql_path != LOST_BREADWINNER_SCRIPTS["script4"]["path"] and os.path.exists(temp_sql_path):
            try:
                os.remove(temp_sql_path)
                logger.info(f"Удален временный файл: {temp_sql_path}")
            except Exception as e:
                logger.warning(f"Не удалось удалить временный файл {temp_sql_path}: {str(e)}")
    
    # Сохранение результатов
    save_success = save_results_to_csv(results, "kormilech")
    
    return save_success

def main():
    """Основная функция программы"""
    logger.info("Начало выполнения программы")
    
    # Проверка существования директории скриптов
    if not os.path.exists(SQL_SCRIPTS_DIR):
        logger.error(f"Директория со скриптами не найдена: {SQL_SCRIPTS_DIR}")
        logger.error("Укажите корректный путь к директории скриптов")
        return
    
    # Проверка наличия всех SQL файлов
    all_scripts = [
        OPEKA_SCRIPTS["script1"]["path"],
        OPEKA_SCRIPTS["script2"]["path"],
        OPEKA_SCRIPTS["script3"]["path"],
        YOUNG_FAMILY_SCRIPTS["script1"]["path"],
        YOUNG_FAMILY_SCRIPTS["script2"]["path"],
        YOUNG_FAMILY_SCRIPTS["script3"]["path"],
        LOST_BREADWINNER_SCRIPTS["script1"]["path"],
        LOST_BREADWINNER_SCRIPTS["script2"]["path"],
        LOST_BREADWINNER_SCRIPTS["script3"]["path"],
        LOST_BREADWINNER_SCRIPTS["script4"]["path"]
    ]
    
    missing_files = []
    for file_path in all_scripts:
        if not os.path.exists(file_path):
            missing_files.append(file_path)
    
    if missing_files:
        logger.warning("Отсутствуют следующие SQL файлы:")
        for file_path in missing_files:
            logger.warning(f"  - {file_path}")
        logger.warning("Убедитесь, что все необходимые SQL файлы находятся в каталоге")
    
    # Выполнение всех задач
    try:
        logger.info("Обработка категории 'Опека'")
        opeka_success = process_opeka()
        
        logger.info("Обработка категории 'Молодая семья'")
        young_family_success = process_young_family()
        
        logger.info("Обработка категории 'Потеря кормильца'")
        lost_breadwinner_success = process_lost_breadwinner()
        
        # Вывод результатов
        logger.info("Результаты выполнения:")
        logger.info(f"  - Опека: {'Успешно' if opeka_success else 'С ошибками'}")
        logger.info(f"  - Молодая семья: {'Успешно' if young_family_success else 'С ошибками'}")
        logger.info(f"  - Потеря кормильца: {'Успешно' if lost_breadwinner_success else 'С ошибками'}")
        
    except Exception as e:
        logger.error(f"Произошла ошибка при выполнении программы: {str(e)}")
    
    logger.info("Программа завершена")

if __name__ == "__main__":
    main()
