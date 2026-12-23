"""Editorial hypotheses. Topic selection is never asset identification or a return estimate."""

import re

VERSION = "conditional-channels-v1"

# Channel, transmission condition, countercase, monitor, economic horizon (not price timing).
CHANNELS = {
    "inflation": (
        "Inflacja i realne rentowności",
        "Jeśli trwała presja cenowa przesunie oczekiwaną ścieżkę stóp w górę, wyższe realne rentowności mogą obniżyć bieżącą wartość odległych zysków.",
        "Przejściowy wzrost cen energii może nie zmienić inflacji bazowej ani decyzji banku centralnego.",
        "Inflacja bazowa, oczekiwania inflacyjne i realna rentowność obligacji.",
        "miesiące",
    ),
    "rates": (
        "Koszt kapitału",
        "Gdy rosną rentowności długoterminowe, przepływy odległe w czasie tracą więcej na wartości przy niezmienionych prognozach.",
        "Wzrost oczekiwanych zysków może zrównoważyć efekt wyższej stopy dyskontowej.",
        "Krzywa dochodowości, realne stopy i rewizje zysków.",
        "dni do kwartałów",
    ),
    "earnings": (
        "Jakość wyniku",
        "Jeśli wzrost sprzedaży przekłada się na marżę i gotówkę, spółka może finansować inwestycje bez nowego długu.",
        "Wzrost należności lub jednorazowa korzyść podatkowa mogą zawyżać obraz rentowności.",
        "Przepływy operacyjne, marża brutto i należności względem sprzedaży.",
        "kwartały",
    ),
    "guidance": (
        "Prognozy zarządu",
        "Jeżeli zmiana prognozy wynika z trwałej zmiany zamówień, może przesunąć oczekiwany poziom przychodów i wykorzystania mocy.",
        "Przesunięcie terminu dostaw może zmienić kwartał rozpoznania przychodu bez utraty zamówienia.",
        "Portfel zamówień, anulacje i prognoza marży.",
        "kolejne kwartały",
    ),
    "trade": (
        "Dostęp do rynku",
        "Jeżeli ograniczenia obejmą istotną linię produktów, mniejszy wolumen może podnieść koszt jednostkowy i obniżyć marżę.",
        "Licencje, inne rynki zbytu lub zmiana produktu mogą ograniczyć ubytek sprzedaży.",
        "Zakres regulacji, daty wejścia w życie i udział regionu w sprzedaży.",
        "kwartały",
    ),
    "commodities": (
        "Koszty i ceny surowców",
        "Wzrost ceny surowca może poprawić marżę producenta netto i obciążyć odbiorcę, który nie może przenieść kosztu na klientów.",
        "Kontrakty terminowe, zapasy i zabezpieczenia opóźniają zmianę ceny realizowanej.",
        "Wolumen, koszty wydobycia, zabezpieczenia i termin odnowienia umów.",
        "tygodnie do kwartałów",
    ),
    "credit": (
        "Płynność i refinansowanie",
        "Jeśli odpływ finansowania wymusi sprzedaż aktywów, niezrealizowane straty mogą obciążyć kapitał.",
        "Bufor płynności lub dostęp do finansowania zabezpieczonego może zmniejszyć skalę sprzedaży.",
        "Przepływy depozytów, spread kredytowy i terminy spłaty długu.",
        "dni do miesięcy",
    ),
    "supply": (
        "Ciągłość dostaw",
        "Brak kluczowego komponentu może ograniczyć realizację zamówień i zwiększyć koszty transportu.",
        "Zapasy i alternatywni dostawcy mogą podtrzymać produkcję.",
        "Czas dostaw, zapasy oraz koncentracja dostawców.",
        "tygodnie do kwartałów",
    ),
    "currency": (
        "Przeliczenie walut",
        "Silniejszy dolar może obniżyć wartość zagranicznych przychodów po przeliczeniu na USD.",
        "Koszty w tej samej walucie i zabezpieczenia mogą skompensować część zmiany.",
        "Sprzedaż w stałych kursach i waluty kosztów. Waluta notowania nie wystarcza.",
        "kwartały",
    ),
    "growth": (
        "Popyt i wykorzystanie mocy",
        "Utrzymujące się osłabienie popytu może ścisnąć marże w firmach o wysokich kosztach stałych.",
        "Wzrost płac realnych lub wcześniejsze zamówienia mogą podtrzymać sprzedaż.",
        "Nowe zamówienia, dochody realne i zapasy.",
        "kwartały",
    ),
    "regulation": (
        "Warunki prowadzenia działalności",
        "Jeżeli nowe wymogi obejmą główny produkt, koszty zgodności mogą zmniejszyć rentowność sprzedaży.",
        "Wyłączenia lub okres przejściowy mogą ograniczyć koszty dostosowania.",
        "Ostateczny tekst decyzji, wyjątki i harmonogram.",
        "miesiące",
    ),
    "crypto": (
        "Płynność obrotu",
        "Ograniczenie wypłat na istotnej platformie może utrudnić arbitraż i zwiększyć różnice cen między giełdami.",
        "Płynność na innych platformach może wystarczyć do obsługi zleceń.",
        "Status wypłat, głębokość rynku i różnice kwotowań.",
        "godziny do dni",
    ),
    "fiscal": (
        "Polityka fiskalna",
        "Jeśli dodatkowe wydatki trafią do krajowych dostawców, mogą zwiększyć ich zamówienia.",
        "Wyższe koszty finansowania deficytu lub podwyżki podatków mogą osłabić impuls popytowy.",
        "Uchwalone wydatki, emisje długu i terminy realizacji.",
        "kwartały",
    ),
}
ALIASES = {
    "monetary": "rates",
    "stability": "credit",
    "liquidity": "credit",
    "sanctions": "trade",
    "geopolitics": "supply",
    "recession": "growth",
    "jobs": "growth",
    "gdp": "growth",
    "crypto_regulation": "regulation",
}


def note(event):
    labels = [event["category"], *(event.get("categories") or [])]
    title = event["title"].casefold()
    if re.search(
        r"exchange rate|stronger (?:usd|dollar)|weaker (?:usd|dollar)|kurs walut|umocnienie dolara",
        title,
    ):
        labels.insert(0, "currency")
    if re.search(r"withdrawal|wypłat", title) and "crypto" in labels:
        labels.insert(0, "crypto")
    if "inflation" in labels:
        labels.insert(0, "inflation")
    key = next(
        (ALIASES.get(k, k) for k in labels if ALIASES.get(k, k) in CHANNELS), None
    )
    if not key:
        return None
    channel, condition, countercase, watch, horizon = CHANNELS[key]
    return {
        "version": VERSION,
        "kind": "editorial_hypothesis",
        "id": key,
        "channel": channel,
        "condition": condition,
        "countercase": countercase,
        "watch": watch,
        "horizon": horizon,
    }
