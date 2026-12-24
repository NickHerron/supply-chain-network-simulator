from app.domain.validation import disconnected_customers, validate_network
from app.packs import list_packs, pack_network


def test_builtin_packs_are_valid_and_connected():
    assert len(list_packs()) == 3
    for pack in list_packs():
        network = pack_network(pack["id"])
        assert validate_network(network) == []
        assert disconnected_customers(network) == []
        assert any(entity.entity_type == "customer" for entity in network.entities)
