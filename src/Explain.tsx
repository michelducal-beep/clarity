import {
  useState,
  useLayoutEffect,
  useId,
  useRef,
  type ReactNode,
} from "react";
import { createPortal } from "react-dom";

const definitions = {
  spread: [
    "Rozproszenie",
    "Pokazuje, jak równomiernie rozkłada się kapitał.",
    "Im wyższy wynik, tym mniej portfel zależy od jednej pozycji.",
    "Od 1 odejmujemy HHI, czyli sumę kwadratów udziałów. Wynik mnożymy przez 100. Jedna pozycja daje 0, cztery równe dają 75. Wskaźnik pomija korelacje.",
  ],
  div: [
    "Dywersyfikacja",
    "Pokazuje, na ile inwestycje różnią się pod względem ryzyka.",
    "Wyższy wynik oznacza większe zróżnicowanie. Nawet wiele spółek może tracić jednocześnie.",
    "W demo rozkład kapitału i ryzyka ma wagę 40%, niezależność zmian cen 35%, a sektory, regiony i waluty 25%. Wagę ostatniej części koryguje pokrycie danych. Historia jest syntetyczna.",
  ],
  live: [
    "Dywersyfikacja",
    "Mierzy, jak silnie powiązane są pozycje w portfelu.",
    "Wyższa wartość oznacza mniejszą zależność między pozycjami.",
    "Od 1 odejmujemy średnią bezwzględnych korelacji ważonych udziałami par i skalujemy do 100. Przy wystarczającej próbie sesje spadkowe odpowiadają za 30% oceny. Jedna pozycja daje 0. Zależności mogą się zmienić.",
  ],
  rating: [
    "Ocena portfela",
    "Łączna ocena wymaga odrębnego modelu.",
    "Sama dywersyfikacja nie opisuje jakości portfela.",
    "Brak łącznej oceny w danych Live. W analizie możesz sprawdzić dostępne miary ryzyka.",
  ],
  quarter: [
    "Symulacja kwartalna",
    "Wynik środkowy to mediana zmian wartości w ciągu 63 sesji.",
    "Połowa symulacji wypada poniżej mediany, połowa powyżej. Zakres obejmuje środkowe 80% wyników.",
    "Demo losuje bloki do 20 sesji z danych syntetycznych i buduje 1000 ścieżek. P10 i P90 to progi, poniżej których wypada około 10% i 90% wyników. Rzeczywisty wynik może wyjść poza ten zakres.",
  ],
  outlook: [
    "Perspektywa kwartalna",
    "Opisuje możliwe zmiany portfela w ciągu trzech miesięcy.",
    "Rozpiętość scenariuszy pomaga ocenić niepewność.",
    "Brak wyniku kwartalnego dla tego portfela. Symulacje warunkowe nie gwarantują przyszłego zwrotu.",
  ],
  exposure: [
    "Ekspozycja portfela",
    "To część wartości portfela powiązana z wydarzeniem.",
    "Większy udział oznacza szersze powiązanie. Procent nie określa wielkości zysku ani straty.",
    "Sumujemy udziały powiązanych pozycji. Każde aktywo liczy się raz, nawet jeśli prowadzi do niego kilka powiązań. Brak danych nie oznacza zera.",
  ],
  importance: [
    "Istotność wydarzenia",
    "Pokazuje siłę powiązania wiadomości z portfelem.",
    "Wyższy wynik pomaga ustalić kolejność przeglądania wiadomości. Kierunek zmiany ceny pozostaje nieznany.",
    "Pozycje bezpośrednie wchodzą z pełną wagą, pośrednie z połową. W Live udział pośredni dodatkowo zależy od zakresu i wiarygodności powiązania.",
  ],
  history: [
    "Historyczne reakcje",
    "Porównanie zachowania aktywów po podobnych wydarzeniach.",
    "Mediana opisuje środkowy wynik. Szersze pasmo oznacza większy rozrzut reakcji.",
    "Dla dostępnych analogii porównujemy zmiany z benchmarkiem. P10–P90 obejmuje środkowe 80% obserwacji. Mała próba ogranicza wiarygodność.",
  ],
  beta: [
    "Beta",
    "Wrażliwość na zmiany benchmarku.",
    "Beta 1 oznacza podobną skalę reakcji, ujemna wskazuje na przeciwny kierunek.",
    "Kowariancję zwrotów z benchmarkiem dzielimy przez wariancję benchmarku. Wynik zależy od okresu i wyboru indeksu.",
  ],
  corr: [
    "Korelacja",
    "Opisuje wspólny ruch stóp zwrotu.",
    "Blisko +1 oznacza podobny kierunek, blisko −1 przeciwny. Zero nie wyklucza zależności nieliniowej.",
    "Kowariancję dzielimy przez iloczyn odchyleń standardowych. W czasie kryzysu wynik może się zmienić.",
  ],
  risk: [
    "Wkład w ryzyko",
    "Pokazuje udział pozycji w zmienności całego portfela.",
    "Duży wkład może wynikać z wagi lub wspólnych ruchów cen. Ujemny wkład może tłumić wahania.",
    "Waga pozycji i kowariancja z portfelem określają jej wkład. Wynik zależy od próby.",
  ],
  vol: [
    "Zmienność roczna",
    "Typowa skala wahań zwrotów w ujęciu rocznym.",
    "Wyższa wartość oznacza większe wahania w obu kierunkach.",
    "Odchylenie standardowe zwrotów przeliczamy na rok pierwiastkiem z liczby okresów. Skrajne ruchy mogą być większe.",
  ],
  var: [
    "VaR 95%",
    "Próg straty dla jednego okresu.",
    "W około 5% najgorszych obserwacji strata może przekraczać ten próg.",
    "Próg wynika z dolnego percentyla zwrotów. To nie jest maksymalna możliwa strata.",
  ],
  es: [
    "ES / CVaR",
    "Średnia strata w ogonie rozkładu.",
    "Pokazuje skalę strat po przekroczeniu progu VaR.",
    "Uśredniamy straty wśród najgorszych wyników przy poziomie 95%. Mała próba zwiększa niepewność.",
  ],
  sharpe: [
    "Sharpe",
    "Średni zwrot w relacji do zmienności.",
    "Wyższy współczynnik oznacza więcej zwrotu na jednostkę wahań.",
    "Średnią ponad próg 0% odnosimy do odchylenia standardowego. Przy zerowej zmienności iloraz jest nieokreślony.",
  ],
  sortino: [
    "Sortino",
    "Zwrot względem ryzyka spadków.",
    "Wyższy wynik oznacza korzystniejszą relację zwrotu do ujemnych wahań.",
    "Średni zwrot ponad 0% odnosimy do odchylenia po stronie spadków. Bez spadków wynik może być niedostępny.",
  ],
  hhi: [
    "Koncentracja HHI",
    "Mierzy skupienie kapitału.",
    "Im bliżej 1, tym większa dominacja jednej pozycji.",
    "Sumujemy kwadraty wag. Dwie równe pozycje dają 0,5. Miara pomija wspólne ruchy cen.",
  ],
  effective: [
    "Efektywne pozycje",
    "Liczba równych pozycji o tej samej koncentracji.",
    "Wynik znacznie niższy od liczby aktywów wskazuje na przewagę dużych pozycji.",
    "Dzielimy 1 przez sumę kwadratów wag (HHI). Nie uwzględniamy korelacji.",
  ],
  draw: [
    "Maksymalne obsunięcie",
    "Najgłębszy spadek od wcześniejszego szczytu.",
    "Większa głębokość oznacza dotkliwszą historyczną stratę.",
    "Porównujemy kolejne wartości ze wcześniejszym maksimum i wybieramy najgłębszy spadek. Wynik zależy od okresu.",
  ],
  stress: [
    "Stres cenowy",
    "Miara napięcia widocznego w cenach.",
    "Wyższy wynik wskazuje na większe napięcie.",
    "Porównujemy skalę ujemnych zwrotów z 21 sesji z 60–252 wcześniejszymi oknami. Wynik to pozycja w tym rozkładzie. Nie mierzy bezpośrednio emocji inwestorów.",
  ],
  fear: [
    "Presja spadkowa",
    "Wskaźnik strachu oparty na zachowaniu cen.",
    "Wyższy poziom oznacza silniejsze oznaki presji sprzedażowej.",
    "Uśredniamy stres spadkowy, udział tracących pozycji z 21 sesji oraz odwrócone rangi obsunięcia i impetu. Nie jest to ankieta ani prawdopodobieństwo spadku.",
  ],
  sentiment: [
    "Sentyment cenowy",
    "Przybliżenie nastroju na podstawie cen.",
    "Wyższy wynik wskazuje na korzystniejszy obraz cenowy.",
    "Uśredniamy rangi impetu z 21 sesji, obsunięcia i odwróconej miary spadków. Nie obejmuje opinii ani treści wiadomości.",
  ],
  coverage: [
    "Pokrycie danych",
    "Część portfela, dla której dostępne są dane.",
    "Niższe pokrycie oznacza mniej pełny obraz.",
    "Sumujemy wagi pozycji z rozpoznaną klasyfikacją w danym wymiarze. Brak klasyfikacji nie wyklucza ekspozycji.",
  ],
};
export const liveKeys = [
  "vol",
  "var",
  "es",
  "sharpe",
  "sortino",
  "live",
  "hhi",
  "effective",
  "draw",
  "stress",
  "fear",
  "sentiment",
] as const;
type Key = keyof typeof definitions;
export function Info({
  id,
  value,
  children,
  extra,
  next,
  className = "learn",
}: {
  id: Key;
  value?: string;
  children?: ReactNode;
  extra?: ReactNode;
  next?: () => void;
  className?: string;
}) {
  const ref = useRef<HTMLDialogElement>(null),
    uid = useId(),
    start = useRef(0);
  const [title, what, why, how] = definitions[id];
  const [open, setOpen] = useState(false);
  useLayoutEffect(() => {
    if (open) ref.current?.showModal();
  }, [open]);
  function close() {
    ref.current?.close();
  }
  return (
    <>
      <button
        type="button"
        className={className}
        aria-haspopup="dialog"
        aria-label={"Wyjaśnij: " + title + (value ? " · " + value : "")}
        onClick={() => setOpen(true)}
      >
        {children ?? "ⓘ"}
      </button>
      {open &&
        createPortal(
          <dialog
            onClose={() => setOpen(false)}
            className="explain"
            ref={ref}
            aria-labelledby={uid}
            onClick={(e) => {
              if (e.target === e.currentTarget) close();
            }}
          >
            <section>
              <header
                onPointerDown={(e) => {
                  start.current = e.clientY;
                  e.currentTarget.setPointerCapture(e.pointerId);
                }}
                onPointerUp={(e) => {
                  if (e.clientY - start.current > 50) close();
                }}
              >
                <h2 id={uid}>{title}</h2>
                <button
                  aria-label="Zamknij"
                  onPointerDown={(e) => e.stopPropagation()}
                  onClick={close}
                >
                  ×
                </button>
              </header>
              {value && (
                <strong>{value === "—" ? "Brak danych" : value}</strong>
              )}
              <p>{what}</p>
              {extra}
              <h3>Jak to odczytać?</h3>
              <p>{why}</p>
              <details
                onToggle={(e) => {
                  if (e.currentTarget.open)
                    e.currentTarget.scrollIntoView({ block: "nearest" });
                }}
              >
                <summary>Jak to obliczamy?</summary>
                <p>{how}</p>
              </details>
              {next && (
                <button
                  className="moreInfo"
                  onClick={() => {
                    close();
                    next();
                  }}
                >
                  {id === "quarter" || id === "outlook"
                    ? "Otwórz symulator"
                    : "Analiza portfela"}
                  　→
                </button>
              )}
            </section>
          </dialog>,
          document.body,
        )}
    </>
  );
}
export function Bar({
  value,
  blue = false,
}: {
  value: number | null;
  blue?: boolean;
}) {
  if (value == null || !Number.isFinite(value)) return null;
  const count = blue ? 10 : 4;
  return (
    <span aria-hidden="true" className={"metricTrack" + (blue ? " blue" : "")}>
      {Array.from({ length: count }, (_, i) => (
        <i key={i}>
          <i
            style={{
              width: Math.min(100, Math.max(0, value * count - i * 100)) + "%",
            }}
          />
        </i>
      ))}
    </span>
  );
}
export function Exposure({
  share,
  count,
  total,
  children,
}: {
  share: number | null;
  count: number;
  total?: number;
  children?: ReactNode;
}) {
  const label =
    share == null || !Number.isFinite(share)
      ? "—"
      : share.toLocaleString("pl", {
          style: "percent",
          maximumFractionDigits: 2,
        });
  const visual = (
    <span className="exBar">
      <span>
        Ekspozycja <b>{label}</b>
      </span>
      <Bar blue value={share == null ? null : 100 * share} />
    </span>
  );
  return children ? (
    <Info
      id="exposure"
      className="exFull"
      value={label}
      extra={
        <>
          <p>
            {count} z {total} pozycji
          </p>
          <Bar blue value={share == null ? null : 100 * share} />
          {children}
        </>
      }
    >
      <span>Ekspozycja</span>
      <b>{label} ⓘ</b>
      <Bar blue value={share == null ? null : 100 * share} />
    </Info>
  ) : (
    visual
  );
}
