import pyodbc
from app.db.get_db_connection import get_db_connection
from app.schemas.chat import UserProfile


def get_list_users():
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        if not conn:
            raise Exception("No se pudo establecer la conexión con la base de datos.")
        
        cursor = conn.cursor()
        
        cursor.execute("""
                       SELECT 
                       UA_ID id, 
                       CONCAT(UA_NAME, ' ', UA_LASTNAME) name,
                       UA_ROLE role, 
                       UA_EMAIL email, 
                       UA_DEPARTMENT department,
                       UA_STATUS status
                       FROM DBO.USER_ACCOUNT WHERE UA_STATE = 'V'
                       """)
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
    except pyodbc.Error as db_ex:
            if conn:
                conn.rollback()
            raise db_ex
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()