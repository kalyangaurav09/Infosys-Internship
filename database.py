"""PostgreSQL adapter for the SQL used by BugFlow.

Local development continues to use sqlite3 directly.
"""


import sqlite3


class Row(dict):
    def __iter__(self):
        return iter(self.values())

    def __getitem__(self, key):
        if isinstance(key, int):
            return tuple(self.values())[key]
        return super().__getitem__(key)


class Result:
    def __init__(self, cursor):
        self.cursor = cursor

    def _row(self, values):
        if values is None:
            return None
        return Row(zip((column.name for column in self.cursor.description), values))

    def fetchone(self):
        return self._row(self.cursor.fetchone())

    def fetchall(self):
        return [self._row(values) for values in self.cursor.fetchall()]

    def __iter__(self):
        for values in self.cursor:
            yield self._row(values)


class Postgres:
    def __init__(self, url):
        import psycopg
        self.connection = psycopg.connect(url, connect_timeout=10)

    @staticmethod
    def sql(statement):
        return statement.replace("?", "%s").replace(" BLOB ", " BYTEA ")

    def execute(self, statement, params=()):
        import psycopg
        try:
            return Result(self.connection.execute(self.sql(statement), params))
        except psycopg.IntegrityError as exc:
            raise sqlite3.IntegrityError(str(exc)) from exc

    def executemany(self, statement, rows):
        with self.connection.cursor() as cursor:
            cursor.executemany(self.sql(statement), rows)

    def commit(self):
        self.connection.commit()

    def rollback(self):
        self.connection.rollback()

    def close(self):
        self.connection.close()
