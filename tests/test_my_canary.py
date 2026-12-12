"""Test tự viết cho Bonus B1 — StickyRouter giữ nguyên cohort theo session."""

from lab.canary import StickyRouter


def test_session_stays_sticky_when_percent_increases():
    """Tăng tỉ lệ canary 5% -> 25% -> 50% không được đổi cohort của session đang mở.

    Test này sẽ FAIL nếu `assign` bốc thăm lại theo `canary_percent` ở mỗi lượt.
    """
    r = StickyRouter(salt="logix")
    r.set_percent(5)
    # Tìm session có bucket trong [10, 49] để ban đầu là stable (5%) nhưng sẽ thành canary nếu bốc lại ở 50%
    sid = next(f"ticket-{i}" for i in range(1000) if 10 <= r.bucket(f"ticket-{i}") < 50)
    assert r.assign(sid) == "stable"

    r.set_percent(25)
    assert r.assign(sid) == "stable"

    r.set_percent(50)
    assert r.assign(sid) == "stable"


def test_abort_drains_existing_canary_and_routes_new_to_stable():
    """Sau abort: session mới luôn về stable, session canary cũ giữ cohort và được trả về có thứ tự để drain."""
    r = StickyRouter(salt="logix")
    r.set_percent(100)
    assert r.assign("sess-b") == "canary"
    assert r.assign("sess-a") == "canary"

    r.set_percent(0)
    assert r.assign("sess-stable") == "stable"

    to_drain = r.abort()
    assert to_drain == ["sess-a", "sess-b"]
    assert r.aborted is True
    assert r.canary_percent == 0

    # Session đang mở vẫn giữ cohort cũ trong lúc drain
    assert r.assign("sess-a") == "canary"
    # Session mới sau abort luôn đi stable kể cả nếu set_percent lại
    r.set_percent(100)
    assert r.assign("sess-new") == "stable"

    # Sau khi đóng ticket thì giải phóng khỏi assignments
    r.end_session("sess-a")
    assert "sess-a" not in r.assignments
