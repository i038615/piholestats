from app.db import (
    ALLOWED_STATUSES,
    BLOCKED_STATUSES,
    build_top_clients_for_domain_query,
    build_top_domains_query,
    min_timestamp_for_range,
)


def test_min_timestamp_for_range_values():
    now = 1_700_000_000
    assert min_timestamp_for_range("1h", now=now) == now - 3600
    assert min_timestamp_for_range("24h", now=now) == now - 86400
    assert min_timestamp_for_range("7d", now=now) == now - 604800
    assert min_timestamp_for_range("30d", now=now) == now - 2592000
    assert min_timestamp_for_range("all", now=now) is None


def test_build_top_domains_query_with_timeframe():
    sql, params = build_top_domains_query(
        client_id="192.168.1.10",
        statuses=BLOCKED_STATUSES,
        min_timestamp=1_700_000_000,
        limit=25,
    )

    assert "FROM queries" in sql
    assert '"timestamp" >= ?' in sql
    assert "status IN" in sql
    assert params[0] == "192.168.1.10"
    assert params[-2] == 1_700_000_000
    assert params[-1] == 25


def test_build_top_domains_query_all_time():
    sql, params = build_top_domains_query(
        client_id="192.168.1.11",
        statuses=ALLOWED_STATUSES,
        min_timestamp=None,
        limit=10,
    )

    assert '"timestamp" >= ?' not in sql
    assert params[0] == "192.168.1.11"
    assert params[-1] == 10


def test_build_top_clients_for_domain_query_with_timeframe():
    sql, params = build_top_clients_for_domain_query(
        domain="ads.example.com",
        min_timestamp=1_700_000_000,
        limit=25,
    )

    assert "GROUP BY client" in sql
    assert "allowed_calls" in sql
    assert "blocked_calls" in sql
    assert '"timestamp" >= ?' in sql
    assert params[0] == ALLOWED_STATUSES[0]
    assert params[len(ALLOWED_STATUSES)] == BLOCKED_STATUSES[0]
    assert params[-3] == "ads.example.com"
    assert params[-2] == 1_700_000_000
    assert params[-1] == 25


def test_build_top_clients_for_domain_query_all_time():
    sql, params = build_top_clients_for_domain_query(
        domain="video.example.com",
        min_timestamp=None,
        limit=50,
    )

    assert '"timestamp" >= ?' not in sql
    assert params[-2] == "video.example.com"
    assert params[-1] == 50
