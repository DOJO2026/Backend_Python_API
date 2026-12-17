import json
import pyodbc
from app.db.get_db_connection import get_db_connection


def get_user_profile(search: str):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        if not conn:
            raise Exception("No se pudo establecer la conexión con la base de datos.")
        
        terms = search.split()

        sql = """
            SELECT TOP 1
                   CONCAT(UA_NAME, ' ', UA_LASTNAME) name,
                   UA_ROLE role,
                   UA_EMAIL email,
                   UA_DEPARTMENT department,
                   UA_AVATAR_INITIAL avatarInitials,
                   UA_AVATAR_URL avatarUrl,
                   UA_STATUS status,
                   UA_TOKENS_QUOTA tokensQuota,
                   UA_QUOTA_PERCENT quotaPercent,
                   UA_PERMISSIONS permissions,
                   UA_PREFERENCES preferences
            FROM DBO.USER_ACCOUNT
        """
        params = []

        if terms:
            conditions = []
            for term in terms:
                safe = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                conditions.append(
                    "(CONCAT(UA_NAME, ' ', UA_LASTNAME) LIKE ? ESCAPE '\\' "
                    "OR UA_DNI LIKE ? ESCAPE '\\')"
                )
                params.extend([f"%{safe}%", f"%{safe}%"])
            sql += " WHERE " + " AND ".join(conditions)

        sql += " ORDER BY UA_ID"

        cursor = conn.cursor()
        cursor.execute(sql, params)

        row = cursor.fetchone()
        if row is None:
            return []

        columns = [col[0] for col in cursor.description]
        # return [dict(zip(columns, row)) for row in cursor.fetchall()]
        data=dict(zip(columns, row))
        data["permissions"] = json.loads(data["permissions"]) if data["permissions"] else []
        data["preferences"] = json.loads(data["preferences"]) if data["preferences"] else {}
         
        return data

    except pyodbc.Error as db_ex:
        raise db_ex
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()