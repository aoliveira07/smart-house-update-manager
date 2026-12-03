from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_ingress_exposes_global_marketplace_link_without_auto_acceptance():
    html = (ROOT / "smart_house_update_manager" / "templates" / "index.html").read_text(encoding="utf-8")
    assert 'href="/marketplace"' in html
    assert 'target="_top"' in html
    assert "não aceita esse aviso automaticamente" in html
