from src.contract_signing import ContractRequest, approve_contract


def test_high_value_contract_waits_for_human_review():
    request = ContractRequest("loan-42", 5_000_001, "Northstar Treasury", b"pdf", "cert", "key")

    assert approve_contract(request) is False


def test_normal_contract_can_enter_signing_flow():
    request = ContractRequest("loan-43", 4_999_999, "Northstar Treasury", b"pdf", "cert", "key")

    assert approve_contract(request) is True
