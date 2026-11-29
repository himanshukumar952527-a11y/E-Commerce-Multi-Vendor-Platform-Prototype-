
from sqlalchemy import create_engine, text
from config import Config

# Create PostgreSQL database engine
engine = create_engine(
    Config.DATABASE_URL.replace(
        "postgresql://",
        "postgresql+psycopg://",
        1
    ),
    pool_pre_ping=True
)

# Test database connection
def test_connection():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
            print("Supabase Database Connected Successfully!")
            return True

    except Exception as error:
        print("Database Connection Failed:", error)
        return False
# Fetch all database table names
def get_tables():
    try:
        with engine.connect() as connection:
            result = connection.execute(text("""
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'public'
                ORDER BY table_name;
            """))

            tables = [row[0] for row in result]

            print("\nAvailable Database Tables:")
            for table in tables:
                print("-", table)

            return tables

    except Exception as error:
        print("Unable to fetch tables:", error)
        return []