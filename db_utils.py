import psycopg2
import jaydebeapi
import os

def execute_sql(preset, login, password, sql):
    db_type = preset.get('db_type')
    if db_type == 'postgres':
        try:
            conn = psycopg2.connect(
                host=preset['host'],
                port=preset['port'],
                dbname=preset['dbname'],
                user=login,
                password=password
            )
            cur = conn.cursor()
            cur.execute(sql)
            if cur.description:
                columns = [desc[0] for desc in cur.description]
                rows = cur.fetchall()
            else:
                columns = []
                rows = []
            conn.commit()
            cur.close()
            conn.close()
            return {'columns': columns, 'rows': rows}
        except Exception as e:
            return {'error': str(e)}
    elif db_type == 'ibmdb2':
        try:
            jar_path = preset['jar_path']
            jdbc_url = preset['jdbc_url']
            driver = preset['jdbc_driver']
            conn = jaydebeapi.connect(driver, jdbc_url, [login, password], jar_path)
            curs = conn.cursor()
            curs.execute(sql)
            if curs.description:
                columns = [desc[0] for desc in curs.description]
                rows = curs.fetchall()
            else:
                columns = []
                rows = []
            conn.commit()
            curs.close()
            conn.close()
            return {'columns': columns, 'rows': rows}
        except Exception as e:
            return {'error': str(e)}
    else:
        return {'error': 'Неизвестный тип БД'} 