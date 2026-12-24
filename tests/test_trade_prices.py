"""取引価格の取り直しのテスト。API には接続せず、手元の DuckLake に書く。

実行: uv run python -m unittest discover -s tests
(shared/ に dataset-shared を置いておく。README の「更新」)
"""

import contextlib
import sqlite3
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main  # noqa: E402

QUARTERS = main._generate_quarters((2022, 1), (2026, 4))
OLD, REVISED, UNPUBLISHED = (2022, 1), (2025, 3), (2026, 4)


class Api:
    """四半期ごとの件数を返す API の代わり。"""

    def __init__(self, counts):
        self.counts = counts
        self.calls = []

    def get_real_estate_prices(self, *, year, quarter, area, price_classification):
        self.calls.append((year, quarter))
        return [
            {"Type": "宅地(土地)", "TradePrice": str(n)}
            for n in range(self.counts.get((year, quarter), 0))
        ]


class TradePricesTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.conn = duckdb.connect()
        self.addCleanup(self.conn.close)
        self.conn.execute("INSTALL ducklake; LOAD ducklake; INSTALL sqlite; LOAD sqlite;")
        self.catalog = f"{tmp.name}/work.sqlite"
        self.data = f"{tmp.name}/data"
        self.attach()
        self.conn.execute("CREATE SCHEMA reinfolib._source")
        refresh = mock.patch.object(main.fdl_read, "refresh")
        refresh.start()
        self.addCleanup(refresh.stop)

    def attach(self):
        self.conn.execute(
            f"ATTACH 'ducklake:{self.catalog}' AS reinfolib "
            f"(DATA_PATH '{self.data}', META_TYPE 'sqlite', DATA_INLINING_ROW_LIMIT 0)"
        )

    def ingest(self, counts, on):
        api = Api(counts)
        with mock.patch.object(main, "date", mock.Mock(wraps=date, min=date.min, today=lambda: on)):
            main.ingest_trade_prices(self.conn, api, areas=["13"], quarters=QUARTERS)
        return api.calls

    def rows(self):
        return dict(
            ((y, q), n)
            for y, q, n in self.conn.execute(
                f"SELECT _year, _quarter, count(*) FROM {main.TABLE} GROUP BY ALL"
            ).fetchall()
        )

    def test_recent_quarter_grows_after_publication(self):
        first = {q: 2 for q in QUARTERS if q <= (2026, 2)}
        self.ingest(first, date(2026, 10, 1))
        self.assertEqual(self.rows(), first)
        revised = {**first, OLD: 9, REVISED: 5}

        # 間隔の中では、まだ持っていない四半期だけを取りに行く
        self.assertEqual(self.ingest(revised, date(2026, 10, 30)), [(2026, 3), UNPUBLISHED])
        self.assertEqual(self.rows(), first)

        # 間隔が過ぎると、直近の四半期だけを取り直して置き換える
        calls = self.ingest(revised, date(2026, 10, 31))
        self.assertEqual(calls, QUARTERS[-main.TRADE_REFRESH_QUARTERS:])
        self.assertEqual(self.rows(), {**first, REVISED: 5})

        # 続けて流しても行は増えない
        self.ingest(revised, date(2026, 10, 31))
        self.assertEqual(self.rows(), {**first, REVISED: 5})

    def test_quarters_fetched_without_a_record_are_fetched_again(self):
        first = {q: 2 for q in QUARTERS if q <= (2026, 2)}
        self.ingest(first, date(2026, 10, 1))
        self.conn.execute(f"DROP TABLE {main.TRADE_STATE_TABLE}")
        self.ingest({**first, REVISED: 5}, date(2026, 10, 2))
        self.assertEqual(self.rows()[REVISED], 5)

    def test_empty_answer_keeps_the_rows(self):
        first = {q: 2 for q in QUARTERS if q <= (2026, 2)}
        self.ingest(first, date(2026, 10, 1))
        self.ingest({**first, REVISED: 0}, date(2026, 12, 1))
        self.assertEqual(self.rows()[REVISED], 2)

    def test_compact_keeps_the_revised_rows_of_a_file_older_than_the_schema_version(self):
        first = {q: 2 for q in QUARTERS if q <= (2026, 2)}
        self.ingest(first, date(2026, 10, 1))
        # 公開中のカタログと同じ状態にする。全四半期が1つのファイルに入っていて、そのファイルは
        # テーブルの最初の schema_version より前のスナップショットで足されている
        main.compact_source(self.conn)
        self.conn.execute("DETACH reinfolib")
        with contextlib.closing(sqlite3.connect(self.catalog)) as catalog:
            catalog.execute(
                "UPDATE ducklake_schema_versions "
                "SET begin_snapshot = (SELECT max(snapshot_id) FROM ducklake_snapshot) "
                "WHERE table_id IS NOT NULL"
            )
            catalog.commit()
        self.attach()

        self.ingest({**first, REVISED: 5}, date(2026, 12, 1))
        with self.assertLogs(main.logger, "WARNING"):
            main.compact_source(self.conn)
        self.assertEqual(self.rows(), {**first, REVISED: 5})


if __name__ == "__main__":
    unittest.main()
