"""Desde la raíz: pip install playwright && playwright install chromium && python tests/montos.py"""
from pathlib import Path
from playwright.sync_api import sync_playwright

html = Path("index.html").read_text(encoding="utf-8")
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page()
    page.set_default_timeout(2500)
    url = "https://finanzas.invalid/"
    page.route("**/*", lambda r: r.fulfill(body=html, content_type="text/html")
               if r.request.url == url else r.abort())
    page.goto(url)
    invalid = ["", " ", "-2", "abc", "12abc", "1,234", "1.234", "1,2,3",
               "12.3456", "1 2", "1.23,45", "2e3", "1$2", "9007199254740993"]
    valid = {"12,50": 12.5, "12.50": 12.5, "1,234.56": 1234.56,
             "1.234,56": 1234.56, "1,234,567": 1234567, "$ 12,5": 12.5,
             "42": 42, "0": 0}
    def records():
        return page.evaluate("JSON.parse(localStorage.fin_v1 || '[]')")

    page.click("#addOut")
    for value in invalid + ["0", "12,50"]:
        page.fill("#mMon", value)
        page.click("#fMov [type=submit]")
        if value != "12,50":
            assert not records(), value
    assert records()[0]["monto"] == 12.5
    page.click("[data-v=pagos]")
    page.fill("#pNom", "Prueba")
    page.fill("#pDia", "15")
    for value in ["1.234", "0", "1.234,56"]:
        page.fill("#pMon", value)
        page.click("#fPago [type=submit]")
        if value != "1.234,56":
            assert len(records()) == 1
    assert records()[1]["monto"] == 1234.56
    page.click("[data-v=pres]")
    field = page.locator("#pr-Comida")
    for value, expected in valid.items():
        field.fill(value)
        field.press("Tab")
        assert records()[2]["v"].get("Comida", 0) == expected, value
    for value in ["12.50"] + invalid + ["0"]:
        field.fill(value)
        field.press("Tab")
        assert records()[2]["v"].get("Comida") == (None if value == "0" else 12.5), value
    page.fill("#ingMes", "12,50")
    page.click("#usarAhorro")
    assert records()[2]["v"]["Ahorro"] == 2.5
    page.fill("#ingMes", "0,01")
    page.click("#usarAhorro")
    page.reload()
    assert records()[2]["v"]["Ahorro"] == 2.5
    assert [r["monto"] for r in records()[:2]] == [12.5, 1234.56]
    browser.close()
    print("Montos verificados")
