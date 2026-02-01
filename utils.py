import re
import os
from werkzeug.security import safe_join
from typing import Optional, List, Dict, Any

def validate_filename(filename: str) -> bool:
    """Валидация имени файла"""
    if not filename:
        return False
    
    # Запрещенные символы
    forbidden_chars = ['<', '>', ':', '"', '|', '?', '*', '\\', '/']
    if any(char in filename for char in forbidden_chars):
        return False
    
    # Запрещенные имена файлов Windows
    forbidden_names = ['CON', 'PRN', 'AUX', 'NUL', 'COM1', 'COM2', 'COM3', 'COM4', 
                      'COM5', 'COM6', 'COM7', 'COM8', 'COM9', 'LPT1', 'LPT2', 
                      'LPT3', 'LPT4', 'LPT5', 'LPT6', 'LPT7', 'LPT8', 'LPT9']
    
    name_without_ext = os.path.splitext(filename)[0].upper()
    if name_without_ext in forbidden_names:
        return False
    
    return True

def validate_file_extension(filename: str, allowed_extensions: set) -> bool:
    """Валидация расширения файла"""
    if not filename:
        return False
    
    file_ext = os.path.splitext(filename)[1].lower()
    return file_ext in allowed_extensions

def safe_path_join(base_path: str, *paths) -> Optional[str]:
    """Безопасное соединение путей с проверкой на path traversal"""
    try:
        full_path = safe_join(base_path, *paths)
        if full_path is None:
            return None
        
        # Дополнительная проверка - путь должен начинаться с base_path
        abs_base = os.path.abspath(base_path)
        abs_full = os.path.abspath(full_path)
        
        if not abs_full.startswith(abs_base):
            return None
        
        return full_path
    except Exception:
        return None

def sanitize_sql_content(content: str) -> str:
    """Базовая санитизация SQL контента"""
    # Удаляем потенциально опасные комментарии
    content = re.sub(r'--.*$', '', content, flags=re.MULTILINE)
    
    # Удаляем многострочные комментарии
    content = re.sub(r'/\*.*?\*/', '', content, flags=re.DOTALL)
    
    return content.strip()

def validate_sql_file_size(file_path: str, max_size: int) -> bool:
    """Проверка размера SQL файла"""
    try:
        if os.path.exists(file_path):
            return os.path.getsize(file_path) <= max_size
        return False
    except Exception:
        return False

def is_safe_sql_operation(sql: str) -> bool:
    """Проверка безопасности SQL операции"""
    sql_upper = sql.upper().strip()
    
    # Запрещенные операции
    dangerous_operations = [
        'DROP', 'DELETE', 'TRUNCATE', 'ALTER', 'CREATE', 'INSERT', 'UPDATE',
        'GRANT', 'REVOKE', 'EXEC', 'EXECUTE', 'SP_', 'XP_'
    ]
    
    for operation in dangerous_operations:
        if operation in sql_upper:
            return False
    
    return True

def log_security_event(event_type: str, details: Dict[str, Any], user: str = None, ip: str = None):
    """Логирование событий безопасности"""
    import logging
    logger = logging.getLogger('security')
    
    log_data = {
        'event_type': event_type,
        'user': user,
        'ip': ip,
        'details': details,
        'timestamp': str(datetime.now())
    }
    
    logger.warning(f'Security event: {log_data}')

def rate_limit_check(ip: str, attempts: Dict[str, List[float]], max_attempts: int, timeout: int) -> bool:
    """Проверка ограничений на попытки"""
    import time
    
    now = time.time()
    if ip not in attempts:
        attempts[ip] = []
    
    # Удаляем старые попытки
    attempts[ip] = [attempt for attempt in attempts[ip] if now - attempt < timeout]
    
    return len(attempts[ip]) < max_attempts

def record_attempt(ip: str, attempts: Dict[str, List[float]], success: bool):
    """Запись попытки"""
    import time
    
    now = time.time()
    if ip not in attempts:
        attempts[ip] = []
    
    if success:
        # При успешной попытке очищаем историю
        attempts[ip].clear()
    else:
        # Добавляем неудачную попытку
        attempts[ip].append(now) 