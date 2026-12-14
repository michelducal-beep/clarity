from playwright.sync_api import expect


def ledger(page):
    page.evaluate("location.hash='search'")
    page.get_by_label("Operacja").select_option("in")
    page.get_by_label("Kwota łączna").fill("2500")
    page.get_by_role("button", name="Zapisz transakcję · Gotówka").click()
    expect(page.get_by_text("Brak pozycji.", exact=False).first).to_be_visible()
    page.evaluate("location.hash='search'")
    page.get_by_label("Ilość jednostek").fill("3")
    page.get_by_label("Tylko dostępna gotówka").check()
    page.get_by_role("button", name="Zapisz transakcję").click()
    expect(page.locator("body")).to_contain_text("3 szt.")
    page.evaluate("location.hash='search'")
    page.get_by_label("Operacja").select_option("sell")
    page.get_by_label("Ilość jednostek").fill("1")
    page.get_by_role("button", name="Zapisz transakcję").click()
    expect(page.locator("body")).to_contain_text("2 szt.")
    page.evaluate("location.hash='notifications'")
    page.get_by_role("button", name="Oznacz wszystkie jako przeczytane").click()
    expect(page.locator("body")).to_contain_text("Nieprzeczytane · 0")
    page.evaluate("localStorage.clear()")
    page.goto(page.url.split("#")[0]+"#home")
    page.reload()
    page.locator("section[data-page=home]").wait_for()


def knowledge(page):
    page.get_by_role("button", name="Odczytaj konfigurację").click()
    expect(page.locator("body")).to_contain_text("EODHD")
    page.evaluate("location.hash='knowledge'")
    page.get_by_label("Ticker, ISIN lub nazwa").fill("NVDA")
    page.get_by_role("button", name="Przeszukaj rejestr").click()
    expect(page.locator("body")).to_contain_text("NVIDIA")
    page.get_by_text("Import składu ETF").click()
    page.get_by_label("Skład funduszu").set_input_files(
        {
            "name": "holdings.csv",
            "mimeType": "text/csv",
            "buffer": b"ticker,weight\nNVDA,0.5\nAAPL,0.5",
        }
    )
    page.get_by_role("button", name="Sprawdź skład").click()
    expect(page.locator("body")).to_contain_text("Pokrycie 100.00%")
    page.get_by_role("button", name="Rozwiń skład portfela").click()
    expect(page.locator("body")).to_contain_text("Pokrycie · 100.00%")
