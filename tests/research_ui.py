from playwright.sync_api import expect


def check_research(page):
    """Public synthetic experiment. Does not read or write persistent records."""
    page.evaluate("location.hash='research'")
    expect(page.get_by_role("heading", name="Research Lab", exact=True)).to_be_visible()
    page.locator("select[name=horizon]").select_option("20")
    page.get_by_role("button", name="Uruchom test historyczny").click()
    expect(page.get_by_text("Dane syntetyczne · 36 ocen")).to_be_visible(timeout=12000)
    expect(page.get_by_text("Kroczący", exact=True)).to_be_visible()
    expect(page.get_by_role("button", name="Eksportuj raport JSON")).to_be_enabled()
    page.locator("select[name=horizon]").select_option("1")
    expect(page.get_by_text("Kroczący", exact=True)).to_have_count(0)
    page.locator("nav").get_by_role("button",name="Start",exact=True).click()
    page.locator("section[data-page=home]").wait_for()
