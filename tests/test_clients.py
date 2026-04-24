import pytest

from src.clients import Role, RoleClient, get_client_for_role


def test_role_enum_has_five_members():
    expected = {"delegate_a", "delegate_b", "mediator", "persona_a", "persona_b"}
    assert {r.value for r in Role} == expected


def test_get_client_for_role_returns_tagged_instance(monkeypatch):
    # Ensure env var is set so clients initialise.
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")

    client_a = get_client_for_role(Role.DELEGATE_A)
    client_b = get_client_for_role(Role.DELEGATE_B)
    assert isinstance(client_a, RoleClient)
    assert client_a.role is Role.DELEGATE_A
    assert client_b.role is Role.DELEGATE_B
    assert client_a is not client_b


def test_role_client_has_system_prompt_base(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")
    client = get_client_for_role(Role.MEDIATOR)
    assert client.system_prompt_base
    assert "mediator" in client.system_prompt_base.lower()


def test_role_client_missing_api_key_raises(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    # Force re-initialisation by asking for a role the module hasn't constructed yet.
    from src.clients import _RoleClients, Role as R
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        _RoleClients.build(R.PERSONA_A)
