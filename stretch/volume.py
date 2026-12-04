def volume_check(baseline: int, observed: int, minimum: float = 0.75) -> dict:
    """Nhận số hàng nền, số quan sát cùng cửa sổ và ngưỡng tối thiểu.
    Trả {"volume_ratio": float hoặc None, "action": "WARN" hoặc "PASS"}.
    Mẫu số 0 cho tỷ lệ None. Báo lỗi với số hàng âm hoặc ngưỡng ngoài đoạn từ 0 đến 1.
    260/1.000 = 0,26, thấp hơn 0,75 nên WARN.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch5 s45–s58.
    """
    from math import isfinite
    if baseline < 0 or observed < 0 or not isfinite(minimum) or not 0 <= minimum <= 1:
        raise ValueError("Invalid volume inputs")
    ratio = observed / baseline if baseline else None
    return {"volume_ratio": ratio, "action": "WARN" if ratio is None or ratio < minimum else "PASS"}


def freshness_check(checked_at: str, latest_published_at: str, max_minutes: float = 15) -> dict:
    """Nhận thời điểm kiểm và mốc công bố mới nhất dạng ISO-8601 có múi giờ (chấp nhận hậu tố Z).
    Trả {"age_minutes": float, "action": "WARN" hoặc "PASS"}.
    WARN khi tuổi dữ liệu lớn hơn ngưỡng; đúng bằng ngưỡng vẫn PASS.
    Báo lỗi khi thiếu múi giờ, khi mốc công bố nằm sau thời điểm kiểm, hoặc ngưỡng không dương hay không hữu hạn.
    Kiểm 08:20, mốc mới nhất 08:01 cho 19 phút, lớn hơn 15 nên WARN.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch5 s45–s58.
    """
    from datetime import datetime
    from math import isfinite
    checked, latest = (datetime.fromisoformat(v.replace("Z", "+00:00")) for v in (checked_at, latest_published_at))
    if checked.tzinfo is None or latest.tzinfo is None or not isfinite(max_minutes) or max_minutes <= 0:
        raise ValueError("Invalid freshness inputs")
    age = (checked - latest).total_seconds() / 60
    if age < 0:
        raise ValueError("Publication is in the future")
    return {"age_minutes": age, "action": "WARN" if age > max_minutes else "PASS"}


def baseline_band(history: list, observed, sensitivity: float = 3, direction: str = "drop") -> dict:
    """Nhận lịch sử cùng khung giờ, giá trị quan sát, hệ số nhạy và hướng theo dõi.
    Kỳ vọng là trung bình lịch sử, độ lệch chuẩn mẫu (n−1), dải là kỳ vọng ± sensitivity·std.
    Trả {"expected", "lower", "upper", "z_score", "action"} với các số làm tròn 2 chữ số.
    direction nhận "drop", "spike" hoặc "both"; WARN khi quan sát ra ngoài dải về phía theo dõi.
    Độ lệch chuẩn 0 cho z_score None và vẫn WARN nếu quan sát khác kỳ vọng theo hướng theo dõi.
    Báo lỗi khi lịch sử dưới 2 điểm, có giá trị âm, không phải số hoặc không hữu hạn (NaN, vô cực),
    sensitivity ≤ 0 hoặc không hữu hạn, direction lạ.
    Lịch sử 940, 984, 1.020 cho dải 861,13–1.101,53; hôm nay 260 nên z ≈ −18,0 và WARN.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch5 s45–s58.
    """
    from math import isfinite
    from statistics import mean, stdev
    values = [*history, observed]
    if (len(history) < 2 or any(type(v) not in (int, float) or not isfinite(v) or v < 0 for v in values)
            or not isfinite(sensitivity) or sensitivity <= 0 or direction not in {"drop", "spike", "both"}):
        raise ValueError("Invalid baseline inputs")
    expected, std = mean(history), stdev(history)
    lower, upper = expected - sensitivity * std, expected + sensitivity * std
    warn = (direction in {"drop", "both"} and observed < lower) or (direction in {"spike", "both"} and observed > upper)
    return {"expected": round(expected, 2), "lower": round(lower, 2), "upper": round(upper, 2),
            "z_score": round((observed - expected) / std, 2) if std else None,
            "action": "WARN" if warn else "PASS"}


def distribution_check(history: list, observed: dict, value: str = "paid", sensitivity: float = 3) -> dict:
    """Nhận lịch sử số hàng theo trạng thái của từng lô (kết quả GROUP BY status) và lô quan sát.
    Tính tỷ trọng của trạng thái value trong mỗi lô rồi so bằng baseline_band(direction="both").
    Trả {"share", "expected", "lower", "upper", "z_score", "action"}.
    Báo lỗi khi một lô có tổng 0, khi số hàng âm hoặc không phải số.
    Ba lô trước có paid 22 %, 23 %, 21 %; lô thứ tư còn 4 % nên WARN.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch5 s45–s58.
    """
    from math import isfinite
    def share(batch):
        if any(type(n) not in (int, float) or not isfinite(n) or n < 0 for n in batch.values()) or sum(batch.values()) <= 0:
            raise ValueError("Invalid distribution")
        return batch.get(value, 0) / sum(batch.values())
    current = share(observed)
    return {"share": round(current, 2), **baseline_band([share(b) for b in history], current, sensitivity, "both")}


def slo_check(good: int, total: int, target: float = 0.99) -> dict:
    """Nhận số lượt tốt, tổng số lượt và mục tiêu SLO trong khoảng (0, 1).
    Trả {"sli": float hoặc None, "budget_remaining": float hoặc None, "action": "PASS" hoặc "WARN"}.
    budget_remaining = 1 − bad/((1 − target)·total), có thể âm. Tổng 0 cho None và PASS.
    So tại đúng biên bằng Fraction. Báo lỗi khi good > total, khi số âm, khi target ngoài (0, 1).
    199/200 = 0,995 ≥ 0,99 nên PASS với budget_remaining 0,5.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch5 s45–s58.
    """
    from fractions import Fraction
    if type(good) is not int or type(total) is not int or not 0 <= good <= total or not 0 < target < 1:
        raise ValueError("Invalid SLO inputs")
    if not total:
        return {"sli": None, "budget_remaining": None, "action": "PASS"}
    target = Fraction(str(target))
    sli = Fraction(good, total)
    budget = 1 - Fraction(total - good, total) / (1 - target)
    return {"sli": float(sli), "budget_remaining": float(budget), "action": "PASS" if sli >= target else "WARN"}
