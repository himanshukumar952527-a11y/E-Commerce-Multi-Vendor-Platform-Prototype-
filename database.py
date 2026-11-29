
from sqlalchemy import create_engine, text
from config import Config

# Validate database configuration
if not Config.DATABASE_URL:
    raise RuntimeError(
        "DATABASE_URL is missing. Please configure it in environment variables."
    )

# Convert PostgreSQL URL to psycopg driver URL
database_url = Config.DATABASE_URL

if database_url.startswith("postgresql://"):
    database_url = database_url.replace(
        "postgresql://",
        "postgresql+psycopg://",
        1
    )

# Create PostgreSQL database engine
engine = create_engine(
    database_url,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=5,
    pool_recycle=1800,
    connect_args={"connect_timeout": 10}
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
