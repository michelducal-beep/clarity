# Clarity na telefonie

Wzorcami są dwie plansze właściciela z 15 grudnia. Nie odtwarzamy ramki ani zegara systemowego. Wspólne elementy w src/Clarity.tsx i src/clarity-ui.css to Dock, Glyph i Horizon. Curve i Structure przyjmują obserwacje i wagi z prywatnej księgi.

Tło przechodzi z #041323 do #010a13. Karty mają obrys #1d3448 i promień 14 px. Niebieski oznacza wybór, turkus odróżnia linię wartości od serii porównawczych. Zakładki mają tekst i stan aria-current. Wykres pełny obsługuje wskaźnik i suwak z klawiaturą.

Nie interpoluj brakujących pomiarów. Brak wyniku oznaczaj kreską. Wagi dotyczą instrumentów bez gotówki. Okresy oddzielone zmianą księgi nie tworzą jednej linii wartości.


## Clarity · 16.12.2026 · DESIGN SYSTEM

Powierzchnie publicznego podglądu w src/surface.css. Margines 16 px, szerokość maksymalna 510 px, promień 14 px, granat #020e19, karta #102338 do #041422. Kwoty w modelu są przeliczane zgodnie z konwencją istniejącego modułu Market. Oddzielamy rozproszenie 1 − HHI od wieloczynnikowej oceny dywersyfikacji.
