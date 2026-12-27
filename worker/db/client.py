import os
import psycopg2
import psycopg2.extras
from dotenv import load_dotenv

load_dotenv()

# Read the database URL from the .env file
DATABASE_URL = os.getenv("DATABASE_URL")


def get_connection():
    """
    Opens and returns a new database connection.

    psycopg2 is the Python driver for PostgreSQL — same role as 'pg' in Node.js.
    cursor_factory=RealDictCursor makes query results return as dicts (like {id: ..., name: ...})
    instead of plain tuples (like (value1, value2)).
    """
    conn = psycopg2.connect(DATABASE_URL)
    return conn


def execute_query(query: str, params: tuple = None):
    """
    Runs a SELECT query and returns all rows as a list of dicts.

    Args:
        query:  The SQL query string. Use %s as placeholder for values, not f-strings.
                Example: "SELECT * FROM tenants WHERE id = %s"
        params: A tuple of values to substitute into the query.
                Example: (tenant_id,)

    Why %s instead of f-strings?
        f-strings build the query by inserting values directly into the string.
        That opens the door to SQL injection attacks.
        %s tells psycopg2 to safely escape the values before inserting them.
    """
    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
            cursor.execute(query, params)
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    finally:
        conn.close()


def execute_write(query: str, params: tuple = None):
    """
    Runs an INSERT, UPDATE, or DELETE query and commits the transaction.

    In SQL, every write operation happens inside a transaction.
    conn.commit() saves the changes permanently.
    If anything goes wrong, conn.rollback() undoes all changes in that transaction.
    """
    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
            cursor.execute(query, params)
            conn.commit()

            # If the query returns data (e.g. INSERT ... RETURNING id), fetch it
            if cursor.description:
                return [dict(row) for row in cursor.fetchall()]
            return None
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()
