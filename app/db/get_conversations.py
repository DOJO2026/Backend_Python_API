import pyodbc
from app.db.get_db_connection import get_db_connection

 
def get_list_conversations(archived: bool | None = None,
                           category: str | None = None,
                           title: str | None = None):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        if not conn:
            raise Exception("No se pudo establecer la conexión con la base de datos.")

        # Solo se agregan los filtros que realmente vienen
        conditions = []
        params = []

        if archived is not None:
            conditions.append("C_ARCHIVED = ?")
            params.append(1 if archived else 0)

        if category:
            conditions.append("C_CATEGORY = ?")
            params.append(category)

        if title:
            conditions.append("C_TITLE LIKE ?")
            params.append(f"%{title}%")   # el % va en el valor, no en el SQL

        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        cursor = conn.cursor()
        cursor.execute(f"""
            SELECT
                C.C_ID,
                C.C_TITLE,
                C.C_UPDATED_AT,
                C.C_DATE_GROUP,
                C.C_PINNED,
                C.C_ARCHIVED,
                C.C_MESSAGE_COUNT,
                C.C_CATEGORY,
                C.C_MODEL_USED,
                C.C_CITED_SOURCES_COUNT ,
                COALESCE(T.totalTokens, 0) AS C_TOTAL_TOKENS
            FROM DBO.CONVERSATION C
            OUTER APPLY (
                SELECT SUM(M.M_TOKENS) AS totalTokens
                FROM DBO.MESSAGE M
                WHERE M.M_CONVERSATION_ID = C.C_ID
            ) T
            {where}
            ORDER BY C_UPDATED_AT DESC
        """, params)

        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
    except pyodbc.Error as db_ex:
            return []
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()