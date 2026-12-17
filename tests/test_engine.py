
import pandas as pd
import pytest

import traceproof


def make_dataset():
    source = pd.DataFrame({
        "order_id": ["1", "2", "3", "4"],
        "order_date": [
            "2025-01-01",
            "2025-01-02",
            "2025-01-03",
            "2025-01-04"
        ],
        "amount": [100, 200, 300, 400]
    })

    target = pd.DataFrame({
        "order_id": ["1", "2", "3", "5", "1"],
        "order_date": [
            "2025-01-01",
            "2025-01-02",
            "2025-01-05",
            "2025-01-05",
            "2025-01-01"
        ],
        "amount": [100, 250, 300, 500, 100]
    })

    return source, target


def make_repair_dataset(isolated_error=False):
    source = pd.DataFrame({
        "order_id": [str(i) for i in range(1, 21)],
        "order_date": pd.date_range(
            "2025-01-01", periods=20
        ),
        "currency": ["USD"] * 20,
        "amount": [100 + i for i in range(20)]
    })

    target = source.copy()

    if isolated_error:
        target.loc[0, "amount"] += 50
    else:
        target["amount"] = target["amount"] * 2

    return source, target


def prepare_repair_data(source, target):
    columns = {
        "key": "order_id",
        "date": "order_date",
        "amount": "amount"
    }

    A = traceproof.prepare(source, columns, "source")
    B = traceproof.prepare(target, columns, "target")

    return A, B


def test_prepare_valid_data():
    source, _ = make_dataset()

    result = traceproof.prepare(
        source,
        traceproof.DEMO_COLS,
        "source"
    )

    assert len(result) == 4
    assert "rec_id" in result.columns
    assert "rec_date" in result.columns
    assert "rec_amount" in result.columns


def test_prepare_missing_column():
    source, _ = make_dataset()

    with pytest.raises(ValueError):
        traceproof.prepare(
            source.drop(columns=["amount"]),
            traceproof.DEMO_COLS,
            "source"
        )


def test_evaluate_detects_discrepancies():
    source, target = make_dataset()

    A = traceproof.prepare(
        source, traceproof.DEMO_COLS, "source"
    )
    B = traceproof.prepare(
        target, traceproof.DEMO_COLS, "target"
    )

    metrics, matching_keys = traceproof.evaluate(
        A, B, 0.01
    )

    assert metrics.missing_in_target == 1
    assert metrics.extra_in_target == 1
    assert metrics.amount_mismatch == 1
    assert metrics.date_mismatch == 1
    assert metrics.duplicate_rows == 1
    assert metrics.issues == 5
    assert matching_keys == {"1"}


def test_generate_demo_reproducible():
    source1, target1, _, _ = traceproof.generate_demo(
        rows=200, seed=42
    )

    source2, target2, _, _ = traceproof.generate_demo(
        rows=200, seed=42
    )

    pd.testing.assert_frame_equal(source1, source2)
    pd.testing.assert_frame_equal(target1, target2)


def test_generate_demo_contains_expected_columns():
    source, target, oracle, truth = traceproof.generate_demo(
        rows=200, seed=42
    )

    expected_columns = {
        "order_id",
        "order_date",
        "region",
        "currency",
        "channel",
        "amount"
    }

    assert set(source.columns) == expected_columns
    assert set(target.columns) == expected_columns
    assert set(oracle.columns) == expected_columns
    assert "fixable (must repair)" in truth
    assert "unfixable (must abstain)" in truth


def test_investigate_repairs_verified_scale_factor():
    source, target = make_repair_dataset()

    A, B = prepare_repair_data(source, target)

    result = traceproof.investigate(
        A,
        B,
        traceproof.Config(min_support=15),
        verbose=False
    )

    assert any(
        repair.hypothesis == "ScaleFactor"
        for repair in result.repairs
    )

    assert result.final.amount_mismatch == 0
    assert result.collateral_total == 0


def test_investigate_abstains_on_isolated_error():
    source, target = make_repair_dataset(
        isolated_error=True
    )

    A, B = prepare_repair_data(source, target)

    result = traceproof.investigate(
        A,
        B,
        traceproof.Config(min_support=15),
        verbose=False
    )

    assert len(result.repairs) == 0
    assert result.final.amount_mismatch == 1
    assert result.residual["amount_mismatch"]["count"] == 1
    assert result.collateral_total == 0
