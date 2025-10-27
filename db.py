import mysql.connector

def get_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="",      # coloque a sua senha do MySQL se tiver
        database="mercado_davi",
        auth_plugin='mysql_native_password'
    )
