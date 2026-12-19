"""Legacy entry point retained for old launch instructions. Never resets a database."""
import database

if __name__ == "__main__":
    database.init_db().close()
    print(f"Database ready: {database.get_db_path()}")
