from flask import Flask, render_template, send_from_directory, abort, redirect, url_for, jsonify, request, send_file, Response, session
import os
import subprocess
from threading import Lock
import fnmatch
import re
from datetime import datetime, timedelta
from urllib.parse import unquote
from io import BytesIO
import urllib.parse
import psutil
from auth import get_current_user, login_user, logout_user, authenticate_user, register_user
import csv
import threading
import time
import json
from functools import wraps
import logging
from logging.handlers import RotatingFileHandler
import secrets
from werkzeug.security import safe_join
from collections import defaultdict
import time
from flask_wtf.csrf import CSRFProtect
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, BooleanField
from wtforms.validators import DataRequired, Email, Length, EqualTo

app = Flask(__name__)

# Безопасная генерация секретного ключа
if not os.path.exists('secret_key.txt'):
    with open('secret_key.txt', 'w') as f:
        f.write(secrets.token_hex(32))

with open('secret_key.txt', 'r') as f:
    app.secret_key = f.read().strip()

app.permanent_session_lifetime = timedelta(minutes=30)

# CSRF защита
csrf = CSRFProtect(app)

# Настройка логирования
if not os.path.exists('logs'):
    os.makedirs('logs')

file_handler = RotatingFileHandler('logs/app.log', maxBytes=10240000, backupCount=10)
file_handler.setFormatter(logging.Formatter(
    '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
))
file_handler.setLevel(logging.INFO)
app.logger.addHandler(file_handler)
app.logger.setLevel(logging.INFO)
app.logger.info('Приложение запущено')

# Rate limiting для защиты от брутфорса
login_attempts = defaultdict(list)
MAX_LOGIN_ATTEMPTS = 5
LOGIN_TIMEOUT = 300  # 5 минут

def is_rate_limited(ip):
    """Проверка ограничений на попытки входа"""
    now = time.time()
    attempts = login_attempts[ip]
    # Удаляем старые попытки
    attempts[:] = [attempt for attempt in attempts if now - attempt < LOGIN_TIMEOUT]
    return len(attempts) >= MAX_LOGIN_ATTEMPTS

def record_login_attempt(ip, success):
    """Запись попытки входа"""
    now = time.time()
    if success:
        # При успешном входе очищаем попытки
        login_attempts[ip].clear()
    else:
        login_attempts[ip].append(now)

# Декоратор для проверки авторизации
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not get_current_user():
            app.logger.warning(f'Попытка доступа к защищенному маршруту без авторизации: {request.endpoint}')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Функция для безопасной работы с путями
def safe_path_join(base_path, *paths):
    """Безопасное соединение путей с проверкой на path traversal"""
    try:
        full_path = safe_join(base_path, *paths)
        if full_path is None:
            return None
        # Дополнительная проверка - путь должен начинаться с base_path
        if not os.path.abspath(full_path).startswith(os.path.abspath(base_path)):
            return None
        return full_path
    except Exception:
        return None

# Структура разделов и подразделов с нужными файлами
SECTIONS = [
    {
        "name": "Жизненные события",
        "folder": "life_events",
        "real_path": r"C:\\Users\\Downloads\\1 - ЖС",
        "subsections": [
            {"name": "Создание молодой семьи", "patterns": ["yungfamily.csv"]},
            {"name": "Опека", "patterns": ["opeka.csv"]},
            {"name": "Потеря кормильца", "patterns": ["kormilech.csv"]},
            {"name": "ШВР и Рождение", "patterns": ["ls_birth.csv", "shvr.csv"]},
            {"name": "Инвалидность", "patterns": ["INV.csv"]},
            {"name": "Дети и Беременность", "patterns": ["ЖС_Беременность.csv", "ЖС_Дети.csv","Уведомления.csv", "Уведомления_Д.csv"]},
        ]
    },
    {
        "name": "Уведомления",
        "folder": "notifications",
        "real_path": r"C:\\Users\\Downloads\\3 - Уведомления",
        "subsections": [
            {"name": "Уведомления ежедневные", "patterns": ["день.csv", "2025.csv"]},
            {"name": "Дубликаты", "patterns": ["Dublicate.csv"]},
            {"name": "Количество уведомлений по которым выполнена отправка", "patterns": ["??.??.????.csv"]},
            {"name": "Отправка уведомлений по Беременности и Дети", "patterns": ["ERS.csv", "CHILD.csv", "Результаты уведомлений_*.csv"]},
            {"name": "Уведомления ежемесячные", "patterns": ["*.csv"], "months_only": True},
            {"name": "Переотправка уведомлений", "patterns": ["??.??.????(ошибки).csv","??.??.????(INV).csv","??.??.????(birth).csv"]},
        ]
    },
    {
        "name": "Рейтинг регионов",
        "folder": "rating_regions",
        "real_path": r"C:\\Users\\Downloads\\2 - Рейтинг регионов",
        "subsections": [
            {"name": "Рейтинг регионов", "patterns": ["LMSZ_condition.csv", "Pres_Poit_valid.csv", "Rating_region.csv"]},
        ]
    },
]

SCRIPTS_DIR = os.path.join(os.path.dirname(__file__), 'scripts')
script_processes = {}
process_lock = Lock()

SQL_SCRIPTS_DIR = r"C:\\Users\\AppData\\Roaming\\DBeaverData\\workspace6\\General\\Scripts"

# Вспомогательная функция для маскировки dblink и пароля
DBLINK_PATTERN = re.compile(r'@\w+', re.IGNORECASE)
PASSWORD_PATTERN = re.compile(r'(password\s*=\s*)([^;\s]+)', re.IGNORECASE)
def mask_dblink(sql_text):
    # Маскируем password=...
    masked = PASSWORD_PATTERN.sub(r'\1***', sql_text)
    return masked

def list_exe_scripts():
    return [f for f in os.listdir(SCRIPTS_DIR) if f.endswith('.exe') or f.endswith('.py')]

def filter_files(files, patterns, months_only=False):
    result = []
    months = [
        'январь', 'февраль', 'март', 'апрель', 'май', 'июнь',
        'июль', 'август', 'сентябрь', 'октябрь', 'ноябрь', 'декабрь'
    ]
    for pat in patterns:
        if months_only and pat == '*.csv':
            for f in files:
                name = f.lower().replace('.csv', '')
                if any(month in name for month in months):
                    result.append(f)
        else:
            result.extend(fnmatch.filter(files, pat))
    return sorted(set(result))

@app.route('/')
@login_required
def index():
    return render_template('index.html', sections=SECTIONS)

@app.route('/dashboard')
@login_required
def dashboard():
    """Современный дашборд с статистикой"""
    current_user = get_current_user()
    
    # Собираем статистику
    stats = {
        'total_files': 0,
        'active_scripts': 0,
        'sql_files': 0,
        'log_entries': 0
    }
    
    # Подсчет файлов по разделам
    for section in SECTIONS:
        if os.path.exists(section["real_path"]):
            try:
                files = [f for f in os.listdir(section["real_path"]) if f.endswith('.csv')]
                stats['total_files'] += len(files)
            except Exception as e:
                app.logger.error(f"Ошибка при подсчете файлов в {section['real_path']}: {e}")
    
    # Подсчет активных скриптов
    with process_lock:
        for script, proc in script_processes.items():
            if proc and proc.poll() is None:
                stats['active_scripts'] += 1
    
    # Подсчет SQL файлов
    if os.path.exists(SQL_SCRIPTS_DIR):
        try:
            sql_files = []
            for root, dirs, files in os.walk(SQL_SCRIPTS_DIR):
                for file in files:
                    if file.endswith('.sql'):
                        sql_files.append(file)
            stats['sql_files'] = len(sql_files)
        except Exception as e:
            app.logger.error(f"Ошибка при подсчете SQL файлов: {e}")
    
    # Подсчет записей в логах
    if os.path.exists(LOGS_DIR):
        try:
            log_count = 0
            for root, dirs, files in os.walk(LOGS_DIR):
                for file in files:
                    if file.endswith(('.log', '.txt')):
                        file_path = os.path.join(root, file)
                        try:
                            with open(file_path, 'r', encoding='utf-8') as f:
                                log_count += len(f.readlines())
                        except:
                            pass
            stats['log_entries'] = log_count
        except Exception as e:
            app.logger.error(f"Ошибка при подсчете логов: {e}")
    
    # Последняя активность (заглушка)
    recent_activities = [
        {
            'action': 'Вход в систему',
            'description': f'Пользователь {current_user} вошел в систему',
            'time': datetime.now().strftime('%H:%M')
        },
        {
            'action': 'Просмотр раздела',
            'description': 'Открыт раздел "Жизненные события"',
            'time': (datetime.now() - timedelta(minutes=5)).strftime('%H:%M')
        }
    ]
    
    login_time = datetime.now().strftime('%d.%m.%Y %H:%M')
    
    return render_template('dashboard.html', 
                         stats=stats, 
                         recent_activities=recent_activities,
                         current_user=current_user,
                         login_time=login_time)

@app.route('/section/<folder>')
@login_required
def section(folder):
    section = next((s for s in SECTIONS if s["folder"] == folder), None)
    if not section:
        abort(404)
    dir_path = section["real_path"]
    subsections = []
    if os.path.exists(dir_path):
        all_files = [f for f in os.listdir(dir_path) if f.endswith('.csv')]
        for sub in section.get("subsections", []):
            files = filter_files(all_files, sub["patterns"], sub.get("months_only", False))
            file_infos = []
            for f in files:
                file_path = os.path.join(dir_path, f)
                mtime = os.path.getmtime(file_path)
                from datetime import datetime
                dt = datetime.fromtimestamp(mtime).strftime('%d.%m.%Y %H:%M')
                file_infos.append({'name': f, 'updated': dt})
            subsections.append({"name": sub["name"], "files": file_infos})
    return render_template('section.html', section=section, subsections=subsections)

@app.route('/download/<folder>/<filename>')
@login_required
def download_file(folder, filename):
    section = next((s for s in SECTIONS if s["folder"] == folder), None)
    if not section:
        app.logger.warning(f'Попытка доступа к несуществующему разделу: {folder}')
        abort(404)
    
    # Безопасная валидация имени файла
    if not filename or not filename.endswith('.csv') or '..' in filename or '/' in filename:
        app.logger.warning(f'Попытка доступа к недопустимому файлу: {filename}')
        abort(400)
    
    dir_path = section["real_path"]
    if not os.path.exists(dir_path):
        app.logger.error(f'Директория не существует: {dir_path}')
        abort(404)
    
    # Безопасное соединение путей
    file_path = safe_path_join(dir_path, filename)
    if not file_path or not os.path.exists(file_path):
        app.logger.warning(f'Файл не найден: {file_path}')
        abort(404)
    
    app.logger.info(f'Скачивание файла: {filename} пользователем: {get_current_user()}')
    return send_from_directory(dir_path, filename, as_attachment=True)

@app.route('/scripts')
@login_required
def scripts():
    scripts = list_exe_scripts()
    display_names = [os.path.splitext(f)[0] for f in scripts]
    script_info = {}
    with process_lock:
        for script in scripts:
            name = os.path.splitext(script)[0]
            proc = script_processes.get(script)
            is_running = proc is not None and proc.poll() is None
            can_stop = proc is not None and is_running
            script_info[name] = {
                'status': 'Запущен' if is_running else 'Остановлен',
                'can_stop': can_stop
            }
    return render_template('scripts.html', scripts=display_names, script_info=script_info)

@app.route('/scripts/run/<script_name>')
@login_required
def run_script(script_name):
    scripts = list_exe_scripts()
    script_file = next((f for f in scripts if os.path.splitext(f)[0] == script_name), None)
    if not script_file:
        abort(404)
    with process_lock:
        if script_file in script_processes and script_processes[script_file].poll() is None:
            pass
        else:
            exe_path = os.path.join(SCRIPTS_DIR, script_file)
            if exe_path.endswith('.py'):
                proc = subprocess.Popen(['python', exe_path], shell=True)
            else:
                proc = subprocess.Popen([exe_path], shell=True)
            script_processes[script_file] = proc
    return render_template('run_result.html', script=script_name, action='run')

@app.route('/scripts/stop/<script_name>')
@login_required
def stop_script(script_name):
    scripts = list_exe_scripts()
    script_file = next((f for f in scripts if os.path.splitext(f)[0] == script_name), None)
    if not script_file:
        abort(404)
    error = None
    with process_lock:
        proc = script_processes.get(script_file)
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:
                try:
                    proc.kill()
                    proc.wait(timeout=3)
                    error = 'Скрипт был принудительно завершён.'
                except Exception:
                    error = 'Не удалось завершить процесс скрипта.'
        else:
            error = 'Скрипт не был запущен или уже завершён.'
    return render_template('run_result.html', script=script_name, action='stop', error=error)

@app.route('/delete/<folder>/<filename>')
@login_required
def delete_file(folder, filename):
    section = next((s for s in SECTIONS if s["folder"] == folder), None)
    if not section:
        app.logger.warning(f'Попытка удаления из несуществующего раздела: {folder}')
        abort(404)
    
    # Безопасная валидация имени файла
    if not filename or not filename.endswith('.csv') or '..' in filename or '/' in filename:
        app.logger.warning(f'Попытка удаления недопустимого файла: {filename}')
        abort(400)
    
    dir_path = section["real_path"]
    if not os.path.exists(dir_path):
        app.logger.error(f'Директория не существует: {dir_path}')
        abort(404)
    
    # Безопасное соединение путей
    file_path = safe_path_join(dir_path, filename)
    if not file_path or not os.path.exists(file_path):
        app.logger.warning(f'Файл для удаления не найден: {file_path}')
        abort(404)
    
    try:
        os.remove(file_path)
        app.logger.info(f'Файл удален: {filename} пользователем: {get_current_user()}')
    except Exception as e:
        app.logger.error(f'Ошибка при удалении файла {filename}: {e}')
        abort(500, f"Ошибка при удалении: {e}")
    
    return redirect(url_for('section', folder=folder))

@app.route('/api/scripts_status')
@login_required
def api_scripts_status():
    scripts = list_exe_scripts()
    result = []
    with process_lock:
        for script in scripts:
            name = os.path.splitext(script)[0]
            proc = script_processes.get(script)
            is_running = proc is not None and proc.poll() is None
            can_stop = proc is not None and is_running
            result.append({
                'name': name,
                'status': 'running' if is_running else 'stopped',
                'can_stop': can_stop
            })
    return jsonify(result)

SQL_CATEGORIES = {
    'ЖС': 'ЖС',
    'Рейтинг регионов': 'Рейтинг регионов',
    'Уведомления': 'Уведомления',
}
SQL_MODES = {
    'auto': 'Автоматически',
    'manual': 'Ручное',
}

def get_sql_dir(category, mode):
    cat = SQL_CATEGORIES.get(category)
    mod = SQL_MODES.get(mode)
    if not cat or not mod:
        return None
    return os.path.join(SQL_SCRIPTS_DIR, cat, mod)

# Получить список SQL-скриптов с датой изменения
@app.route('/sql_scripts/list')
@login_required
def sql_scripts_list():
    category = request.args.get('category')
    mode = request.args.get('mode', 'auto')
    dir_path = get_sql_dir(category, mode)
    if not dir_path or not os.path.exists(dir_path):
        return jsonify([])
    files = [f for f in os.listdir(dir_path) if f.endswith('.sql')]
    result = []
    for f in files:
        file_path = os.path.join(dir_path, f)
        mtime = os.path.getmtime(file_path)
        dt = datetime.fromtimestamp(mtime).strftime('%d.%m.%Y %H:%M')
        result.append({'name': f, 'updated': dt})
    return jsonify(result)

# Получить содержимое скрипта (с маскировкой dblink для не-владельца)
@app.route('/sql_scripts/get')
@login_required
def sql_scripts_get():
    filename = request.args.get('filename')
    mode = request.args.get('mode', 'auto')
    category = request.args.get('category')
    mask = request.args.get('mask', '0') == '1'
    dir_path = get_sql_dir(category, mode)
    if not filename or not filename.endswith('.sql') or not dir_path:
        return abort(400)
    file_path = os.path.join(dir_path, filename)
    if not os.path.exists(file_path):
        return abort(404)
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    if mask:
        content = mask_dblink(content)
    mtime = os.path.getmtime(file_path)
    dt = datetime.fromtimestamp(mtime).strftime('%d.%m.%Y %H:%M')
    return jsonify({'content': content, 'updated': dt})

# Сохранить изменения в скрипте (автоматически обновить дату)
@app.route('/sql_scripts/save', methods=['POST'])
@login_required
def sql_scripts_save():
    data = request.json
    filename = data.get('filename')
    content = data.get('content')
    category = data.get('category')
    mode = data.get('mode', 'auto')
    dir_path = get_sql_dir(category, mode)
    if not filename or not filename.endswith('.sql') or not dir_path:
        return abort(400)
    file_path = os.path.join(dir_path, filename)
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)
    # Дата обновится автоматически
    return jsonify({'status': 'ok'})

# Создать новый скрипт
@app.route('/sql_scripts/create', methods=['POST'])
@login_required
def sql_scripts_create():
    data = request.json
    filename = data.get('filename')
    category = data.get('category')
    mode = data.get('mode', 'auto')
    dir_path = get_sql_dir(category, mode)
    if not filename or not filename.endswith('.sql') or not dir_path:
        return abort(400)
    file_path = os.path.join(dir_path, filename)
    if os.path.exists(file_path):
        return abort(409, 'Файл уже существует')
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write('-- Новый SQL-скрипт\n')
    return jsonify({'status': 'ok'})

@app.route('/sql_scripts')
@login_required
def sql_scripts_page():
    return render_template('sql_scripts.html')

# Получить дерево каталогов и файлов (только .sql)
@app.route('/sql_scripts/tree')
@login_required
def sql_scripts_tree():
    def scan_dir(path):
        items = []
        try:
            for name in sorted(os.listdir(path)):
                full_path = os.path.join(path, name)
                if os.path.isdir(full_path):
                    items.append({
                        'type': 'dir',
                        'name': name,
                        'children': scan_dir(full_path)
                    })
                elif name.endswith('.sql'):
                    items.append({
                        'type': 'file',
                        'name': name
                    })
        except Exception:
            pass
        return items
    tree = scan_dir(SQL_SCRIPTS_DIR)
    return jsonify({'root': SQL_SCRIPTS_DIR, 'tree': tree})

def find_file_case_insensitive(folder, filename):
    for f in os.listdir(folder):
        if f.lower().strip() == filename.lower().strip():
            return os.path.join(folder, f)
    return None

@app.route('/sql_scripts/file')
@login_required
def sql_scripts_file():
    rel_path = request.args.get('path')
    if rel_path:
        rel_path = unquote(rel_path)
    
    app.logger.info(f'Запрос SQL файла: {rel_path} пользователем: {get_current_user()}')
    
    if not rel_path:
        app.logger.warning('Пустой путь к SQL файлу')
        return abort(400)
    
    # Безопасная валидация пути
    if '..' in rel_path or rel_path.startswith('/'):
        app.logger.warning(f'Попытка path traversal: {rel_path}')
        return abort(400)
    
    # Безопасное соединение путей
    abs_path = safe_path_join(SQL_SCRIPTS_DIR, rel_path)
    if not abs_path or not abs_path.endswith('.sql') or not os.path.exists(abs_path):
        # Попробуем найти файл без учёта регистра и лишних пробелов
        parent_dir = os.path.dirname(abs_path) if abs_path else SQL_SCRIPTS_DIR
        filename = os.path.basename(rel_path) if rel_path else ''
        found_path = find_file_case_insensitive(parent_dir, filename)
        if found_path:
            abs_path = found_path
            app.logger.info(f'Файл найден по регистронезависимому поиску: {abs_path}')
        else:
            app.logger.warning(f'SQL файл не найден: {rel_path}')
            return abort(404)
    try:
        with open(abs_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except Exception as e:
        print(f"[ERROR FILE] Ошибка при чтении файла {abs_path}: {e}")
        return abort(500, f"Ошибка при чтении файла: {e}")
        
    from datetime import datetime
    mtime = os.path.getmtime(abs_path)
    dt = datetime.fromtimestamp(mtime).strftime('%d.%m.%Y %H:%M')
    
    # Проверяем, есть ли комментарий с информацией о редакторе
    last_editor = None
    content_to_display = content
    try:
        lines = content.split('\n')
        if lines and lines[0].startswith('-- Last edited by:'):
            # Извлекаем имя редактора и время
            comment = lines[0][len('-- Last edited by:'):].strip()
            parts = comment.split(' at ')
            if len(parts) == 2:
                last_editor = parts[0].strip()
                dt = parts[1].strip()
                print(f'[DEBUG FILE] Найдена информация о редакторе: {last_editor}, {dt}')
                
                # Удаляем комментарий из отображаемого содержимого
                content_to_display = '\n'.join(lines[1:])
    except Exception as e:
        print(f"[ERROR FILE] Ошибка при разборе метаданных: {e}")
    
    # Если информация о редакторе не найдена, используем значение "Неизвестно"
    if not last_editor:
        last_editor = "Неизвестно"
        print(f"[DEBUG FILE] Информация о редакторе не найдена, используем значение по умолчанию: {last_editor}")
    
    print(f"[DEBUG FILE] Возвращаем пользователя: {last_editor}")
    
    # Маскируем пароль для отображения в редакторе
    masked_content = mask_dblink(content_to_display)
    return jsonify({'content': masked_content, 'updated': dt, 'user': last_editor})

# Сохранить изменения в файле
@app.route('/sql_scripts/save_file', methods=['POST'])
@login_required
def sql_scripts_save_file():
    data = request.json
    raw_path = data.get('path')
    print('[DEBUG SAVE] RAW rel_path:', raw_path)
    rel_path = urllib.parse.unquote(raw_path) if raw_path else None
    print('[DEBUG SAVE] DECODED rel_path:', rel_path)
    content = data.get('content')
    abs_path = os.path.abspath(os.path.join(SQL_SCRIPTS_DIR, rel_path))
    print('[DEBUG SAVE] ABSOLUTE PATH:', abs_path)
    dir_norm = os.path.normcase(os.path.normpath(SQL_SCRIPTS_DIR))
    abs_norm = os.path.normcase(os.path.normpath(abs_path))
    if not rel_path or not rel_path.endswith('.sql'):
        return abort(400)
    if not abs_norm.startswith(dir_norm):
        return abort(404)
    # Читаем оригинальный файл
    try:
        with open(abs_path, 'r', encoding='utf-8') as f:
            original_content = f.read()
    except Exception as e:
        print('Ошибка чтения оригинального файла:', e)
        original_content = ''
    # Восстанавливаем пароли по блокам, сохраняя форматирование
    def restore_passwords_blockwise(masked, original):
        # Найдём все password=... в оригинале
        orig_passwords = {}
        for m in PASSWORD_PATTERN.finditer(original):
            # Ключ — вся строка до значения пароля (с пробелами и табуляцией)
            prefix = m.group(1)
            orig_passwords[prefix] = m.group(2)
        # Функция для замены в новом тексте
        def replacer(m):
            prefix = m.group(1)
            value = m.group(2)
            # Если пользователь не менял блок (оставил ***), подставляем оригинальный пароль
            if value == '***' and prefix in orig_passwords:
                return f'{prefix}{orig_passwords[prefix]}'
            return m.group(0)  # иначе оставляем как есть (например, новый пароль)
        # Заменяем только password=***, не трогая остальное
        return PASSWORD_PATTERN.sub(replacer, masked)
    content_to_save = restore_passwords_blockwise(content, original_content)
    
    # Получаем имя текущего пользователя из сессии
    current_user = get_current_user()
    print('[DEBUG SAVE] ТЕКУЩИЙ ПОЛЬЗОВАТЕЛЬ:', current_user)
    
    # Если пользователь не определен, используем "unknown"
    if not current_user:
        current_user = "unknown"
        print('[DEBUG SAVE] Пользователь не определен, используем "unknown"')
    
    # Добавляем комментарий с информацией о редакторе в начало файла
    edit_time = datetime.now().strftime('%d.%m.%Y %H:%M')
    
    # Проверяем, есть ли уже комментарий о редакторе в оригинальном файле
    orig_lines = original_content.split('\n')
    if orig_lines and orig_lines[0].startswith('-- Last edited by:'):
        print('[DEBUG SAVE] Найден существующий комментарий о редакторе')
        # Заменяем существующий комментарий, добавляя его к новому контенту
        editor_line = f'-- Last edited by: {current_user} at {edit_time}'
        # Проверяем, начинается ли контент с нашего комментария
        lines = content_to_save.split('\n')
        if lines and lines[0].startswith('-- Last edited by:'):
            print('[DEBUG SAVE] Заменяем существующий комментарий в новом контенте')
            # Уже есть комментарий, заменяем его
            lines[0] = editor_line
            content_to_save = '\n'.join(lines)
        else:
            print('[DEBUG SAVE] Добавляем комментарий к новому контенту')
            # Нет комментария, добавляем его
            content_to_save = editor_line + '\n' + content_to_save
    else:
        print('[DEBUG SAVE] Комментарий о редакторе не найден, добавляем новый')
        # Добавляем новый комментарий в начало
        content_to_save = f'-- Last edited by: {current_user} at {edit_time}\n{content_to_save}'
    
    print(f'[DEBUG SAVE] Сохраняем комментарий о редакторе: {current_user} at {edit_time}')
    
    # Сохраняем файл
    with open(abs_path, 'w', encoding='utf-8') as f:
        f.write(content_to_save)
    
    # Возвращаем обновленные данные без информации о пользователе
    print('[DEBUG SAVE] Возвращаем ответ без информации о пользователе')
    return jsonify({
        'status': 'ok',
        'updated': edit_time
    })

# Скачать файл
@app.route('/sql_scripts/download')
@login_required
def sql_scripts_download():
    rel_path = request.args.get('path')
    print('DOWNLOAD PATH:', rel_path)
    if rel_path:
        rel_path = unquote(rel_path)
    if not rel_path or not rel_path.endswith('.sql'):
        return abort(400)
    abs_path = os.path.abspath(os.path.join(SQL_SCRIPTS_DIR, rel_path))
    print('ABSOLUTE PATH:', abs_path)
    print('SQL_SCRIPTS_DIR:', SQL_SCRIPTS_DIR)
    if not abs_path.startswith(SQL_SCRIPTS_DIR) or not os.path.exists(abs_path):
        # Попробуем найти файл без учёта регистра и лишних пробелов
        parent_dir = os.path.dirname(abs_path)
        filename = os.path.basename(abs_path)
        found_path = find_file_case_insensitive(parent_dir, filename)
        if found_path:
            abs_path = found_path
            print(f"[DEBUG] File found by case-insensitive search: {abs_path}")
        else:
            print(f"[DEBUG] File not found or path error: {abs_path}")
            try:
                print(f"[DEBUG] Files in {parent_dir}:")
                for f in os.listdir(parent_dir):
                    print(f"    {f!r}")
            except Exception as e:
                print(f"[DEBUG] Could not list files in {parent_dir}: {e}")
            return abort(404)
    # Маскируем пароль и отдаём файл как attachment
    with open(abs_path, 'r', encoding='utf-8') as f:
        content = f.read()
    masked_content = mask_dblink(content)
    buf = BytesIO(masked_content.encode('utf-8'))
    buf.seek(0)
    return send_file(
        buf,
        as_attachment=True,
        download_name=os.path.basename(abs_path),
        mimetype='text/sql'
    )

# Удалить файл
@app.route('/sql_scripts/delete', methods=['POST'])
@login_required
def sql_scripts_delete():
    data = request.json
    raw_path = data.get('path')
    print('RAW rel_path:', raw_path)
    rel_path = urllib.parse.unquote(raw_path) if raw_path else None
    print('DECODED rel_path:', rel_path)
    abs_path = os.path.abspath(os.path.join(SQL_SCRIPTS_DIR, rel_path))
    print('ABSOLUTE PATH:', abs_path)
    print('EXISTS:', os.path.exists(abs_path))
    dir_norm = os.path.normcase(os.path.normpath(SQL_SCRIPTS_DIR))
    abs_norm = os.path.normcase(os.path.normpath(abs_path))
    if not rel_path or not rel_path.endswith('.sql'):
        return abort(400)
    if not abs_norm.startswith(dir_norm):
        return abort(404)
    os.remove(abs_path)
    return jsonify({'status': 'ok'})

@app.route('/api/scripts/run', methods=['POST'])
@login_required
def api_run_script():
    data = request.json
    script_name = data.get('script_name')
    scripts = list_exe_scripts()
    script_file = next((f for f in scripts if os.path.splitext(f)[0] == script_name), None)
    if not script_file:
        return jsonify({'status': 'error', 'message': 'Скрипт не найден'}), 404
    with process_lock:
        if script_file in script_processes and script_processes[script_file].poll() is None:
            return jsonify({'status': 'error', 'message': 'Скрипт уже запущен'}), 409
        exe_path = os.path.join(SCRIPTS_DIR, script_file)
        try:
            if exe_path.endswith('.py'):
                proc = subprocess.Popen(['python', exe_path], shell=True)
            else:
                proc = subprocess.Popen([exe_path], shell=True)
            script_processes[script_file] = proc
        except Exception as e:
            return jsonify({'status': 'error', 'message': f'Ошибка запуска: {e}'})
    return jsonify({'status': 'ok', 'message': 'Скрипт запущен'})

@app.route('/api/scripts/stop', methods=['POST'])
@login_required
def api_stop_script():
    data = request.json
    script_name = data.get('script_name')
    scripts = list_exe_scripts()
    script_file = next((f for f in scripts if os.path.splitext(f)[0] == script_name), None)
    if not script_file:
        print(f'[STOP] Скрипт не найден: {script_name}')
        return jsonify({'status': 'error', 'message': 'Скрипт не найден'}), 404
    error = None
    with process_lock:
        proc = script_processes.get(script_file)
        if proc and proc.poll() is None:
            print(f'[STOP] Останавливаю скрипт: {script_name} (pid={proc.pid})')
            try:
                parent = psutil.Process(proc.pid)
                children = parent.children(recursive=True)
                for child in children:
                    print(f'[STOP] Принудительно завершаю дочерний процесс: pid={child.pid}')
                    child.kill()
                parent.terminate()
                try:
                    parent.wait(timeout=5)
                except Exception:
                    print(f'[STOP] terminate() не сработал, kill()')
                    parent.kill()
                    parent.wait(timeout=3)
                    error = 'Скрипт был принудительно завершён.'
                if parent.is_running():
                    print(f'[STOP] Процесс всё ещё жив, повтор kill()')
                    parent.kill()
                    parent.wait(timeout=3)
                    error = 'Скрипт был принудительно завершён.'
            except Exception as e:
                print(f'[STOP] Ошибка завершения процесса: {e}')
                error = f'Не удалось завершить процесс скрипта: {e}'
        else:
            print(f'[STOP] Скрипт не был запущен или уже завершён: {script_name}')
            error = 'Скрипт не был запущен или уже завершён.'
    if error:
        return jsonify({'status': 'error', 'message': error})
    return jsonify({'status': 'ok', 'message': 'Скрипт остановлен'})

@app.route('/login', methods=['GET', 'POST'])
def login():
    from forms import LoginForm
    
    form = LoginForm()
    error = None
    
    if form.validate_on_submit():
        # Проверка rate limiting
        client_ip = request.remote_addr
        if is_rate_limited(client_ip):
            error = f'Слишком много неудачных попыток входа. Попробуйте через {LOGIN_TIMEOUT // 60} минут.'
            app.logger.warning(f'Rate limit exceeded for IP: {client_ip}')
            return render_template('login.html', form=form, error=error)
        
        username = form.username.data.strip()
        password = form.password.data
        
        app.logger.info(f'Попытка входа пользователя: {username} с IP: {client_ip}')
        
        if authenticate_user(username, password):
            session.permanent = True
            login_user(username)
            record_login_attempt(client_ip, True)
            app.logger.info(f'Успешный вход пользователя: {username} с IP: {client_ip}')
            return redirect(url_for('dashboard'))
        else:
            record_login_attempt(client_ip, False)
            error = 'Неверное имя пользователя или пароль.'
            app.logger.warning(f'Неудачная попытка входа: {username} с IP: {client_ip}')
    elif form.errors:
        error = 'Пожалуйста, исправьте ошибки в форме.'
    
    return render_template('login.html', form=form, error=error)

@app.route('/register', methods=['GET', 'POST'])
def register():
    from forms import RegisterForm
    form = RegisterForm()
    error = None
    
    if request.method == 'POST':
        if form.validate_on_submit():
            username = form.username.data
            password = form.password.data
            password2 = form.password2.data
            
            if password != password2:
                error = 'Пароли не совпадают'
            else:
                ok, msg = register_user(username, password)
                if ok:
                    login_user(username)
                    return redirect(url_for('index'))
                else:
                    error = msg
        else:
            # Если форма не прошла валидацию, показываем ошибки
            for field, errors in form.errors.items():
                for error_msg in errors:
                    error = f"{getattr(form, field).label.text}: {error_msg}"
                    break
                if error:
                    break
    
    return render_template('register.html', form=form, error=error)

@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/search')
@login_required
def search():
    """Поиск по файлам, скриптам и логам"""
    query = request.args.get('q', '').strip()
    category = request.args.get('category', 'all')
    
    if not query:
        return render_template('search.html', results=[], query='', category='all')
    
    results = []
    
    try:
        if category in ['all', 'files']:
            # Поиск по файлам в разделах
            for section in SECTIONS:
                if os.path.exists(section["real_path"]):
                    try:
                        files = [f for f in os.listdir(section["real_path"]) if f.endswith('.csv')]
                        for file in files:
                            if query.lower() in file.lower():
                                results.append({
                                    'type': 'file',
                                    'name': file,
                                    'section': section['name'],
                                    'path': f"/section/{section['folder']}",
                                    'updated': datetime.fromtimestamp(
                                        os.path.getmtime(os.path.join(section["real_path"], file))
                                    ).strftime('%d.%m.%Y %H:%M')
                                })
                    except Exception as e:
                        app.logger.error(f"Ошибка поиска в разделе {section['name']}: {e}")
        
        if category in ['all', 'scripts']:
            # Поиск по SQL скриптам
            if os.path.exists(SQL_SCRIPTS_DIR):
                try:
                    for root, dirs, files in os.walk(SQL_SCRIPTS_DIR):
                        for file in files:
                            if file.endswith('.sql') and query.lower() in file.lower():
                                results.append({
                                    'type': 'sql',
                                    'name': file,
                                    'section': 'SQL скрипты',
                                    'path': f"/sql_scripts?file={os.path.relpath(os.path.join(root, file), SQL_SCRIPTS_DIR)}",
                                    'updated': datetime.fromtimestamp(
                                        os.path.getmtime(os.path.join(root, file))
                                    ).strftime('%d.%m.%Y %H:%M')
                                })
                except Exception as e:
                    app.logger.error(f"Ошибка поиска SQL файлов: {e}")
            
            # Поиск по исполняемым скриптам
            scripts = list_exe_scripts()
            for script in scripts:
                if query.lower() in script.lower():
                    results.append({
                        'type': 'script',
                        'name': script,
                        'section': 'Исполняемые скрипты',
                        'path': f"/scripts",
                        'updated': 'N/A'
                    })
        
        if category in ['all', 'logs']:
            # Поиск по логам
            if os.path.exists(LOGS_DIR):
                try:
                    for root, dirs, files in os.walk(LOGS_DIR):
                        for file in files:
                            if file.endswith(('.log', '.txt')) and query.lower() in file.lower():
                                results.append({
                                    'type': 'log',
                                    'name': file,
                                    'section': 'Логи',
                                    'path': f"/logs/{os.path.relpath(root, LOGS_DIR)}/{file}",
                                    'updated': datetime.fromtimestamp(
                                        os.path.getmtime(os.path.join(root, file))
                                    ).strftime('%d.%m.%Y %H:%M')
                                })
                except Exception as e:
                    app.logger.error(f"Ошибка поиска логов: {e}")
    
    except Exception as e:
        app.logger.error(f"Ошибка поиска: {e}")
    
    app.logger.info(f'Поиск: "{query}" в категории "{category}", найдено {len(results)} результатов')
    
    return render_template('search.html', results=results, query=query, category=category)

# Сохранение логина/пароля и подключения в сессии
@app.route('/sql_scripts/save_credentials', methods=['POST'])
@login_required
def save_credentials():
    data = request.get_json()
    preset = data.get('preset')
    login = data.get('login')
    password = data.get('password')
    if not preset or not login or not password:
        return jsonify({'success': False, 'error': 'Не все поля заполнены'}), 400
    session['db_preset'] = preset
    session['db_login'] = login
    session['db_password'] = password
    return jsonify({'success': True})

# Хранилище потоков для остановки выполнения
running_queries = {}

# Выполнение SQL-запроса
@app.route('/sql_scripts/run_sql', methods=['POST'])
@login_required
def run_sql():
    data = request.get_json()
    sql = data.get('sql')
    preset = data.get('preset')
    query_id = data.get('query_id')
    login = session.get('db_login')
    password = session.get('db_password')
    if not sql or not preset or not login or not password:
        return jsonify({'error': 'Не указаны все параметры или не авторизованы'}), 400
    # Загрузка пресета
    try:
        with open('static/db_presets.json', encoding='utf-8') as f:
            presets = json.load(f)
        preset_obj = next((p for p in presets if p['id'] == preset), None)
        if not preset_obj:
            return jsonify({'error': 'Подключение не найдено'}), 400
    except Exception as e:
        return jsonify({'error': f'Ошибка загрузки пресетов: {e}'})
    # Выполнение в отдельном потоке для возможности остановки
    result = {}
    stop_event = threading.Event()
    def worker():
        try:
            # --- Здесь должен быть ваш код подключения к БД и выполнения SQL ---
            # Например, для PostgreSQL:
            if preset_obj['db_type'] == 'postgres':
                import psycopg2
                conn = psycopg2.connect(
                    host=preset_obj['host'],
                    port=preset_obj['port'],
                    dbname=preset_obj['dbname'],
                    user=login,
                    password=password,
                    connect_timeout=10
                )
                conn.autocommit = True
                cur = conn.cursor()
                cur.execute(sql)
                if cur.description:
                    columns = [desc[0] for desc in cur.description]
                    rows = cur.fetchall()
                    result['columns'] = columns
                    result['rows'] = rows
                else:
                    result['message'] = f'Выполнено: {cur.rowcount} строк.'
                cur.close()
                conn.close()
            # --- IBM DB2 и другие типы можно добавить аналогично ---
            else:
                result['error'] = 'Тип БД не поддерживается.'
        except Exception as e:
            # Если ошибка авторизации — сбрасываем логин/пароль
            if 'password authentication failed' in str(e).lower() or 'authentication failed' in str(e).lower():
                session.pop('db_login', None)
                session.pop('db_password', None)
                result['error'] = 'Ошибка авторизации. Введите логин и пароль заново.'
            else:
                result['error'] = str(e)
    t = threading.Thread(target=worker)
    running_queries[query_id] = {'thread': t, 'stop_event': stop_event}
    t.start()
    t.join(timeout=60)  # максимум 60 секунд на выполнение
    if t.is_alive():
        result['error'] = 'Время выполнения запроса истекло.'
    running_queries.pop(query_id, None)
    return jsonify(result)

# Остановка выполнения SQL-запроса
@app.route('/sql_scripts/stop_sql', methods=['POST'])
@login_required
def stop_sql():
    data = request.get_json()
    query_id = data.get('query_id')
    q = running_queries.get(query_id)
    if q and q['thread'].is_alive():
        # Прервать поток штатно нельзя, но можно пометить через stop_event (если поддерживается)
        # В данном примере просто сообщаем, что остановка запрошена
        return jsonify({'message': 'Остановка поддерживается только для некоторых БД. Запрос будет завершён при первой возможности.'})
    else:
        return jsonify({'message': 'Нет активного запроса.'})

# Путь к директории с логами
LOGS_DIR = os.path.join(os.path.dirname(__file__), 'logs')
# Если директория логов не существует, создаем её
if not os.path.exists(LOGS_DIR):
    os.makedirs(LOGS_DIR, exist_ok=True)

# Страница просмотра логов
@app.route('/logs')
@login_required
def logs_page():
    # Получаем список поддиректорий в директории логов
    directories = []
    try:
        for item in os.listdir(LOGS_DIR):
            item_path = os.path.join(LOGS_DIR, item)
            if os.path.isdir(item_path):
                directories.append(item)
    except Exception as e:
        print(f"Ошибка при получении списка директорий логов: {e}")
    
    return render_template('logs.html', directories=sorted(directories))

# Просмотр файлов логов в выбранной поддиректории
@app.route('/logs/<directory>')
@login_required
def logs_directory(directory):
    dir_path = os.path.join(LOGS_DIR, directory)
    if not os.path.exists(dir_path) or not os.path.isdir(dir_path):
        abort(404)
    
    # Получаем список лог-файлов в выбранной директории
    log_files = []
    try:
        for item in os.listdir(dir_path):
            if item.endswith('.txt') or item.endswith('.log'):
                file_path = os.path.join(dir_path, item)
                mtime = os.path.getmtime(file_path)
                dt = datetime.fromtimestamp(mtime).strftime('%d.%m.%Y %H:%M')
                size = os.path.getsize(file_path)
                size_str = f"{size} байт" if size < 1024 else f"{size/1024:.1f} КБ" if size < 1024*1024 else f"{size/(1024*1024):.1f} МБ"
                log_files.append({'name': item, 'updated': dt, 'size': size_str})
    except Exception as e:
        print(f"Ошибка при получении списка лог-файлов: {e}")
    
    return render_template('logs_directory.html', directory=directory, log_files=sorted(log_files, key=lambda x: x['name'], reverse=True))

# Просмотр содержимого лог-файла
@app.route('/logs/<directory>/<filename>')
@login_required
def view_log(directory, filename):
    file_path = os.path.join(LOGS_DIR, directory, filename)
    if not os.path.exists(file_path) or not os.path.isfile(file_path):
        abort(404)
    
    # Получаем содержимое лог-файла
    content = ''
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except Exception as e:
        content = f"Ошибка при чтении файла: {e}"
    
    mtime = os.path.getmtime(file_path)
    dt = datetime.fromtimestamp(mtime).strftime('%d.%m.%Y %H:%M')
    size = os.path.getsize(file_path)
    size_str = f"{size} байт" if size < 1024 else f"{size/1024:.1f} КБ" if size < 1024*1024 else f"{size/(1024*1024):.1f} МБ"
    
    return render_template('view_log.html', directory=directory, filename=filename, content=content, updated=dt, size=size_str)

# Удаление лог-файла
@app.route('/logs/delete/<directory>/<filename>')
@login_required
def delete_log(directory, filename):
    file_path = os.path.join(LOGS_DIR, directory, filename)
    if not os.path.exists(file_path) or not os.path.isfile(file_path):
        abort(404)
    
    try:
        os.remove(file_path)
    except Exception as e:
        abort(500, f"Ошибка при удалении: {e}")
    
    return redirect(url_for('logs_directory', directory=directory))

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=3000, debug=True)
