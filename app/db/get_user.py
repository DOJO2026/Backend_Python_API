import pyodbc
from app.db.get_db_connection import get_db_connection

def get_user(id: int):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        if not conn:
            raise Exception("No se pudo establecer la conexión con la base de datos.")
        
        cursor = conn.cursor()
        result = cursor.execute("SELECT 1 FROM DBO.USER_ACCOUNT WHERE UA_ID = ?", (id,)).fetchval()
            
        return result

    except pyodbc.Error as db_ex:
        raise db_ex
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()