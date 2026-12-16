from playwright.sync_api import expect


def check_quant(page):
    page.evaluate("location.hash='metrics'")
    page.get_by_text("Clarity Diversification Score", exact=True).wait_for()
    page.get_by_text("Składniki i wagi", exact=True).click()
    page.get_by_role("slider", name="Kapitał i ryzyko").fill("60")
    page.get_by_role(
        "button", name="Ryzyko skrajne i porównanie modeli · API", exact=True
    ).click()
    expect(page.locator("body")).to_contain_text("Niezależne źródła ryzyka PCA")
    expect(page.locator("body")).to_contain_text("EWMA")
    page.evaluate("location.hash='sim'")
    page.get_by_text("Zaawansowane ustawienia Future Lab",exact=True).click()
    page.get_by_text("Future Lab · zmiana wagi, koszty i przepływy", exact=True).click()
    page.get_by_label("Horyzont w miesiącach").fill("12")
    page.get_by_label("Miesięczna wpłata").fill("-100")
    page.get_by_role(
        "button", name="Porównaj symulacje · lokalne API", exact=True
    ).click()
    expect(page.locator("body")).to_contain_text("Wyczerpanie środków")
    expect(page.locator("body")).to_contain_text("500 wspólnych")
    page.locator("nav").get_by_role("button",name="Start",exact=True).click()
    page.locator("section[data-page=home]").wait_for()
