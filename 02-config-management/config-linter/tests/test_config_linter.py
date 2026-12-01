from config_linter import lint_config, parse_interfaces


def test_parser_preserves_interface_context_and_line_numbers():
    blocks = parse_interfaces("hostname r1\ninterface Gi0/1\n description LAN\n!\n")
    assert blocks[0].name == "Gi0/1"
    assert blocks[0].commands == [(3, "description LAN")]


def test_duplicate_ip_is_an_error():
    config = (
        "interface Gi0/1\n ip address 10.0.0.1 255.255.255.0\n"
        "interface Gi0/2\n ip address 10.0.0.1 255.255.255.0\n"
    )
    result = lint_config(config)
    assert any(item["rule"] == "duplicate-ip" for item in result["findings"])
    assert not result["passed"]


def test_missing_description_and_implicit_state_are_reported():
    result = lint_config("interface Gi0/1\n ip address 10.0.0.1 255.255.255.0\n")
    assert {item["rule"] for item in result["findings"]} == {"missing-description", "implicit-state"}


def test_invalid_mask_and_insecure_http_are_errors():
    config = "ip http server\ninterface Gi0/1\n description X\n ip address 10.0.0.1 255.0.255.0\n shutdown\n"
    result = lint_config(config)
    assert {item["rule"] for item in result["findings"]} == {"invalid-ip", "insecure-http"}


def test_clean_config_passes():
    config = "no ip http server\ninterface Gi0/1\n description LAN\n ip address 10.0.0.1 255.255.255.0\n no shutdown\n"
    assert lint_config(config) == {"passed": True, "summary": {"error": 0, "warning": 0, "info": 0}, "findings": []}
