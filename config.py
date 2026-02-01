import os
from datetime import timedelta

class Config:
    """Базовый класс конфигурации"""
    # Безопасность
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    SESSION_COOKIE_SECURE = False  # True для HTTPS
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=30)
    
    # Rate limiting
    MAX_LOGIN_ATTEMPTS = 5
    LOGIN_TIMEOUT = 300  # 5 минут
    
    # Пути к файлам
    SQL_SCRIPTS_DIR = r"C:\Users\AppData\Roaming\DBeaverData\workspace6\General\Scripts"
    SCRIPTS_DIR = os.path.join(os.path.dirname(__file__), 'scripts')
    LOGS_DIR = os.path.join(os.path.dirname(__file__), 'logs')
    
    # Логирование
    LOG_FILE = 'logs/app.log'
    LOG_MAX_BYTES = 10240000  # 10MB
    LOG_BACKUP_COUNT = 10
    
    # Размеры файлов
    MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB
    
    # Поддерживаемые типы файлов
    ALLOWED_EXTENSIONS = {'.csv', '.sql', '.txt', '.log'}
    
    # Настройки БД
    DB_PRESETS_FILE = 'static/db_presets.json'

class DevelopmentConfig(Config):
    """Конфигурация для разработки"""
    DEBUG = True
    TESTING = False

class ProductionConfig(Config):
    """Конфигурация для продакшена"""
    DEBUG = False
    TESTING = False
    SESSION_COOKIE_SECURE = True  # Только для HTTPS

class TestingConfig(Config):
    """Конфигурация для тестирования"""
    DEBUG = True
    TESTING = True

# Словарь конфигураций
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
} 