from app.db.get_db_connection import get_db_connection


def get_conversation(conversation_id: int):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        if not conn:
            raise Exception("No se pudo establecer la conexión con la base de datos.")
    
        cursor = conn.cursor()
        result = cursor.execute("SELECT 1 FROM DBO.CONVERSATION WHERE C_ID = ?", (conversation_id,)).fetchval()
        return result
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
            
    