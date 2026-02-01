from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, BooleanField, TextAreaField, SelectField
from wtforms.validators import DataRequired, Email, Length, EqualTo, ValidationError
import re

class LoginForm(FlaskForm):
    """Форма входа"""
    username = StringField('Имя пользователя', validators=[
        DataRequired(message='Имя пользователя обязательно'),
        Length(min=3, max=50, message='Имя пользователя должно быть от 3 до 50 символов')
    ])
    password = PasswordField('Пароль', validators=[
        DataRequired(message='Пароль обязателен'),
        Length(min=6, message='Пароль должен быть не менее 6 символов')
    ])
    remember_me = BooleanField('Запомнить меня')
    submit = SubmitField('Войти')

class RegisterForm(FlaskForm):
    """Форма регистрации"""
    username = StringField('Имя пользователя', validators=[
        DataRequired(message='Имя пользователя обязательно'),
        Length(min=3, max=50, message='Имя пользователя должно быть от 3 до 50 символов')
    ])
    password = PasswordField('Пароль', validators=[
        DataRequired(message='Пароль обязателен'),
        Length(min=6, message='Пароль должен быть не менее 6 символов')
    ])
    password2 = PasswordField('Подтвердите пароль', validators=[
        DataRequired(message='Подтверждение пароля обязательно'),
        EqualTo('password', message='Пароли не совпадают')
    ])
    submit = SubmitField('Зарегистрироваться')

    def validate_username(self, username):
        """Проверка имени пользователя на специальные символы"""
        if not re.match(r'^[a-zA-Z0-9а-яА-Я_\-\s]+$', username.data):
            raise ValidationError('Имя пользователя может содержать только буквы, цифры, пробелы, дефисы и подчеркивания')

class SQLQueryForm(FlaskForm):
    """Форма для SQL запросов"""
    sql_query = TextAreaField('SQL запрос', validators=[
        DataRequired(message='SQL запрос обязателен')
    ])
    preset = SelectField('Подключение к БД', validators=[
        DataRequired(message='Выберите подключение к БД')
    ])
    submit = SubmitField('Выполнить')

class FileUploadForm(FlaskForm):
    """Форма загрузки файлов"""
    file = StringField('Файл', validators=[
        DataRequired(message='Выберите файл')
    ])
    description = StringField('Описание')
    submit = SubmitField('Загрузить')

class SearchForm(FlaskForm):
    """Форма поиска"""
    query = StringField('Поиск', validators=[
        DataRequired(message='Введите поисковый запрос')
    ])
    category = SelectField('Категория', choices=[
        ('all', 'Все'),
        ('files', 'Файлы'),
        ('scripts', 'Скрипты'),
        ('logs', 'Логи')
    ])
    submit = SubmitField('Найти') 