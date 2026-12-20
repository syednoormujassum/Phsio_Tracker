from pathlib import Path

import yaml


def test_fastapi_routes_cover_shared_openapi_contract(system):
    contract_path = (
        Path(__file__).parents[3]
        / "specs"
        / "001-physio-attendance-tracker"
        / "contracts"
        / "openapi.yaml"
    )
    contract = yaml.safe_load(contract_path.read_text(encoding="utf-8"))
    generated_paths = system.app.openapi()["paths"]
    for path in contract["paths"]:
        assert f"/api{path}" in generated_paths
