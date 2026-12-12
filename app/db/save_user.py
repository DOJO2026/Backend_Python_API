import pyodbc
from app.db.get_db_connection import get_db_connection
from app.schemas.chat import UserProfile
import json


def save_user(user: UserProfile):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        if not conn:
            raise Exception("No se pudo establecer la conexión con la base de datos.")
        
        cursor = conn.cursor()
        
        # Conversión a texto JSON
        permissions_json = json.dumps(
            [getattr(p, "value", p) for p in (user.permissions or [])]
        )
        preferences = user.preferences or {}
        if hasattr(preferences, "model_dump"):
            preferences = preferences.model_dump(by_alias=True)
        preferences_json = json.dumps(preferences, ensure_ascii=False)
        
        if user.id:
            cursor.execute("""
                UPDATE DBO.USER_ACCOUNT
                SET UA_NAME = ?, UA_LASTNAME = ?, UA_DNI = ?, UA_ROLE = ?, UA_EMAIL = ?, 
                    UA_DEPARTMENT = ?, UA_AVATAR_INITIAL = ?, UA_AVATAR_URL = ?, 
                    UA_STATUS = ?, UA_TOKENS_QUOTA = ?, UA_QUOTA_PERCENT = ?, 
                    UA_PERMISSIONS = ?, UA_PREFERENCES = ?
                WHERE UA_ID = ?
                    """,user.name, user.last_name, user.dni, user.role, user.email,
                    user.department, user.avatar_initials, user.avatar_url,user.status,
                    user.tokens_quota, user.quota_percent, permissions_json, preferences_json, user.id)
        else:
            cursor.execute("""
                INSERT INTO DBO.USER_ACCOUNT(UA_NAME, UA_LASTNAME, UA_DNI, UA_ROLE, UA_EMAIL, 
                    UA_DEPARTMENT, UA_AVATAR_INITIAL, UA_AVATAR_URL, 
                    UA_STATUS, UA_TOKENS_QUOTA, UA_QUOTA_PERCENT, 
                    UA_PERMISSIONS, UA_PREFERENCES)
                VALUES (?,?,?,?, ?,?,?,?,?, ?,?,?,?)
            """, user.name, user.last_name, user.dni, user.role, user.email,
                user.department, user.avatar_initials, user.avatar_url, user.status,
                user.tokens_quota, user.quota_percent, permissions_json, preferences_json)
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