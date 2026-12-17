import pyodbc
from app.db.get_db_connection import get_db_connection


def delete_user(id: int):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        if not conn:
            raise Exception("No se pudo establecer la conexión con la base de datos.")
        
        cursor = conn.cursor()
        
        if id:
            cursor.execute("""
                UPDATE DBO.USER_ACCOUNT
                SET UA_STATE = 'A'
                WHERE UA_ID = ?
                    """, id)
        conn.commit()
    except pyodbc.Error as db_ex:
            if conn:
                conn.rollback()
            raise db_ex
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()