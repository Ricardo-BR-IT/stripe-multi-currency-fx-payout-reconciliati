from __future__ import annotations

import decimal
import pytest
from decimal import Decimal

from handler import execute_action, handle_webhook


def test_execute_action_fetch_payout_batches_default() -> None:
    """Test 1: Default sample payload on primary action 'fetch_payout_batches' verifying exact numeric/dict invariants."""
    payload = {
        "payout_id": "po_1NxdK22eZvKYlo2C8K123456",
        "destination_currency": "EUR",
        "source_currency": "USD",
        "stripe_exchange_rate": 0.9234,
        "bank_received_amount": 92340.0,
        "gross_payout_amount": 100000.0,
        "tolerance_threshold_pct": 0.05
    }
    tenant_ctx = {"access_token": "mock_token_123"}

    result = execute_action("fetch_payout_batches", payload, tenant_ctx)

    assert result["action"] == "fetch_payout_batches"
    assert result["success"] is True
    assert result["payout_count"] == 1
    assert len(result["batches"]) == 1

    batch = result["batches"][0]
    assert batch["payout_id"] == "po_1NxdK22eZvKYlo2C8K123456"
    assert batch["source_currency"] == "USD"
    assert batch["destination_currency"] == "EUR"
    assert batch["gross_amount"] == 100000.0
    assert batch["estimated_wire_fee"] == 150.0  # 100000 * 0.0015
    assert batch["net_expected_amount"] == 99850.0  # 100000 - 150
    assert batch["status"] == "pending_reconciliation"

    summary = result["aggregate_summary"]
    assert summary["total_gross_volume"] == 100000.0
    assert summary["total_estimated_fees"] == 150.0
    assert summary["total_net_expected"] == 99850.0

    assert result["stripe_integration"]["sync_status"] == "live_token_present_ready"


@pytest.mark.parametrize("action_name", [
    "fetch_payout_batches",
    "calculate_fx_variance",
    "reconcile_bank_ledger"
])
def test_execute_action_secondary_edge_cases(action_name: str) -> None:
    """Test 2: Secondary action(s) with realistic B2B edge-case values."""
    payload = {
        "payout_id": "po_B2B_EDGE_999",
        "source_currency": "GBP",
        "destination_currency": "USD",
        "gross_payout_amount": 543210.50,
        "stripe_exchange_rate": 1.2755,
        "bank_received_amount": 692800.00,
        "tolerance_threshold_pct": 0.10
    }
    tenant_ctx = {}

    result = execute_action(action_name, payload, tenant_ctx)

    assert result["success"] is True
    assert result["action"] == action_name

    if action_name == "calculate_fx_variance":
        assert "metrics" in result
        assert result["metrics"]["gross_payout_amount"] == 543210.50
        assert result["metrics"]["stripe_exchange_rate"] == 1.2755
        assert isinstance(result["metrics"]["absolute_variance"], float)
        assert isinstance(result["metrics"]["is_within_tolerance"], bool)
    elif action_name == "reconcile_bank_ledger":
        assert "ledger_posting" in result
        assert result["ledger_posting"]["payout_id"] == "po_B2B_EDGE_999"
        assert result["ledger_posting"]["posted_amount"] == 692800.00
        assert result["ledger_posting"]["checksum_verified"] is True


def test_handle_webhook_payout_paid() -> None:
    """Test 3: handle_webhook(...) with a realistic stripe webhook event payload verifying handled is True."""
    event_type = "payout.paid"
    payload = {
        "id": "evt_1NxdK22eZvKYlo2C8K999999",
        "object": "event",
        "data": {
            "object": {
                "id": "po_webhook_123",
                "currency": "usd",
                "destination_currency": "eur",
                "amount": 250000,  # $2,500.00 in cents
                "exchange_rate": 0.9100
            }
        }
    }
    tenant_ctx = {"access_token": "token_abc"}

    response = handle_webhook(event_type, payload, tenant_ctx)

    assert response["handled"] is True
    assert response["event_type"] == "payout.paid"
    assert response["action_triggered"] == "fetch_payout_batches"
    
    exec_result = response["execution_result"]
    assert exec_result["success"] is True
    assert exec_result["batches"][0]["gross_amount"] == 2500.0
    assert exec_result["batches"][0]["destination_currency"] == "EUR"


def test_boundary_zero_and_invalid_values() -> None:
    """Test 4: Boundary / zero / invalid value resilience."""
    # Test zero amounts and zero rates (should not raise ZeroDivisionError)
    payload_zero = {
        "payout_id": "po_zero_test",
        "gross_payout_amount": 0.0,
        "stripe_exchange_rate": 0.0,
        "bank_received_amount": 0.0,
        "tolerance_threshold_pct": 0.0
    }
    tenant_ctx = {}

    result_var = execute_action("calculate_fx_variance", payload_zero, tenant_ctx)
    assert result_var["success"] is True
    assert result_var["metrics"]["implied_bank_exchange_rate"] == 0.0
    assert result_var["metrics"]["absolute_variance"] == 0.0

    result_ledger = execute_action("reconcile_bank_ledger", payload_zero, tenant_ctx)
    assert result_ledger["success"] is True

    # Test unknown action fallback
    result_fallback = execute_action("unknown_custom_action_xyz", {"foo": "bar"}, tenant_ctx)
    assert result_fallback["success"] is True
    assert result_fallback["action"] == "unknown_custom_action_xyz"
    assert result_fallback["fallback_payload_echo"] == {"foo": "bar"}

    # Test invalid payload types raising ValueError
    with pytest.raises(ValueError, match="Payload must be a valid dictionary."):
        execute_action("fetch_payout_batches", "not_a_dict", tenant_ctx)  # type: ignore

    with pytest.raises(ValueError, match="Tenant context must be a valid dictionary."):
        execute_action("fetch_payout_batches", {}, "not_a_dict")  # type: ignore

    # Test unknown webhook event fallback
    webhook_unknown = handle_webhook("customer.created", {"id": "cus_123"}, tenant_ctx)
    assert webhook_unknown["handled"] is True
    assert webhook_unknown["action_triggered"] == "generic_treasury_event"
    assert webhook_unknown["execution_result"]["success"] is True