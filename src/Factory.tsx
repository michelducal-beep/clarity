import { useState } from "react";
import { api } from "./services.js";
type Plan = {
  scope: Record<string, unknown>;
  digest: string;
  estimated_requests: number;
  jobs: string[][];
  limits: {
    providers: Record<
      string,
      { day: { calls: number }; limits: { DAY: number | null } }
    >;
  };
};
type Status = {
  run: Partial<Plan> & {
    status?: string;
    cycle?: number;
    due?: string;
    spent: number;
    cursor: number;
    completed: number;
    errors: { job: string; status: string }[];
  };
  catalog: number;
  models: number;
  predictions: number;
  cards: number;
  complete: number;
  observations: number;
  fear: number;
  events: number;
  verified: number;
  reactions: number;
  versions: number;
  macro: number;
};
type Card = {
  asset: string;
  name: string;
  available: string;
  status: string;
  prices?: {
    start: string;
    end: string;
    count: number;
    issues: string[];
    fear?: { score: number };
  };
};
export function Factory({
  run,
}: {
  run: (fn: () => Promise<void>) => Promise<void>;
}) {
  const [state, set] = useState<Status>(),
    [plan, preview] = useState<Plan>(),
    [hits, show] = useState<Card[]>();
  const [results, models] = useState<{
    groups: number;
    models: {
      asset: string;
      benchmark: string;
      status: string;
      count: number;
      diagnostic?: {
        test_mae: number;
        review: boolean;
        beats_baselines: boolean;
      };
    }[];
  }>();
  const [facts, found] = useState<
    {
      asset: string;
      category: string;
      regime: string | null;
      benchmark: string;
      sample: number;
      median: number;
      horizon: string;
      quality: number;
      available: string;
      stale: boolean;
      revision: string;
      sources: string[];
    }[]
  >();
  const refresh = async () => set(await api("live/factory/status"));
  const job = state?.run;
  return (
    <details>
      <summary>Centrum wiedzy</summary>
      <button onClick={() => run(refresh)}>Odśwież raport</button>
      {state && (
        <>
          <p>
            Katalog {state.catalog} · karty {state.cards} · kompletne{" "}
            {state.complete} · wersje {state.versions}
          </p>
          <p>
            Ceny {state.observations} · wskaźniki presji {state.fear} · serie
            makro {state.macro}
          </p>
          <p>
            Wiadomości {state.events} · zweryfikowane obserwacje{" "}
            {state.verified} · automatyczne reakcje {state.reactions}
          </p>
          <p>
            Wersje badań {state.models} · prognozy w dzienniku{" "}
            {state.predictions}
          </p>
          <button
            onClick={() =>
              run(async () => {
                models(await api("live/factory/validate", {}));
                await refresh();
              })
            }
          >
            Waliduj modele
          </button>
          {results && (
            <>
              <small>
                Grupy porównawcze {results.groups} · maksymalnie 20 największych
                prób
              </small>
              {results.models.map((m, i) => (
                <p key={i}>
                  {m.asset} / {m.benchmark} · n={m.count} · {m.status}
                  {m.diagnostic && (
                    <small>
                      MAE {(m.diagnostic.test_mae * 100).toFixed(2)} pp ·{" "}
                      {m.diagnostic.review
                        ? "wzrost błędu ponad 25%"
                        : "bez sygnału wzrostu ponad 25%"}{" "}
                      ·{" "}
                      {m.diagnostic.beats_baselines
                        ? "poniżej obu błędów odniesienia"
                        : "brak przewagi nad obiema bazami"}
                    </small>
                  )}
                </p>
              ))}
            </>
          )}
          {job?.status && (
            <>
              <p>
                {job.status} · cykl {job.cycle ?? 1}{" "}
                {job.due && " · następny " + job.due} · {job.cursor}/
                {job.jobs?.length} · pełne sukcesy {job.completed} · próby API{" "}
                {job.spent}
              </p>
              {job.errors.map((e, i) => (
                <small key={i}>
                  {e.job} · {e.status}
                </small>
              ))}
              {job.status !== "done" &&
                (["pause", "resume", "cancel"] as const).map((cmd) => (
                  <button
                    key={cmd}
                    onClick={() =>
                      run(async () => {
                        if (
                          cmd === "cancel" &&
                          !confirm(
                            "Zakończyć kolejkę? Zapisane dane pozostaną.",
                          )
                        )
                          return;
                        await api("live/factory/control/" + cmd, {});
                        await refresh();
                      })
                    }
                  >
                    {
                      {
                        pause: "Wstrzymaj",
                        resume: "Wznów",
                        cancel: "Zakończ",
                      }[cmd]
                    }
                  </button>
                ))}
            </>
          )}
          <a
            download="clarity-report.json"
            href={
              "data:application/json;charset=utf-8," +
              encodeURIComponent(JSON.stringify(state, null, 2))
            }
          >
            Pobierz raport JSON
          </a>
        </>
      )}
      <form
        onChange={() => preview(undefined)}
        onSubmit={(e) => {
          e.preventDefault();
          const d = new FormData(e.currentTarget);
          run(async () =>
            preview(
              await api("live/factory/plan", {
                assets: String(d.get("assets"))
                  .split(",")
                  .map((x) => x.trim())
                  .filter(Boolean),
                limit: Number(d.get("limit")),
                budget: Number(d.get("budget")),
                cycles: Number(d.get("cycles")),
                interval_hours: Number(d.get("interval_hours")),
                years: Number(d.get("years")),
                macro: d.has("macro"),
                events: d.has("events"),
                news: d.has("news"),
                seed: d.has("seed"),
              }),
            ),
          );
        }}
      >
        <label>
          Identyfikatory z katalogu po przecinku
          <input name="assets" placeholder="NVDA, AAPL" />
        </label>
        <label>
          Limit instrumentów
          <input
            name="limit"
            type="number"
            defaultValue="10"
            min="1"
            max="500"
            required
          />
        </label>
        <label>
          Lata historii akcji
          <input
            name="years"
            type="number"
            min="1"
            max="15"
            defaultValue="1"
            required
          />
        </label>
        <label>
          Limit prób API · 0 dla danych lokalnych
          <input
            name="budget"
            type="number"
            min="0"
            max="5000"
            defaultValue="0"
            required
          />
        </label>
        <label>
          Liczba cykli
          <input
            name="cycles"
            type="number"
            defaultValue="1"
            min="1"
            max="90"
            required
          />
        </label>
        <label>
          Odstęp po cyklu (godziny)
          <input
            name="interval_hours"
            type="number"
            defaultValue="24"
            min="24"
            max="720"
            required
          />
        </label>
        {Object.entries({
          seed: "Lista startowa 100 akcji i 30 kryptowalut",
          macro: "Makro FRED",
          events: "Kalendarz EODHD",
          news: "Wiadomości",
        }).map(([k, v]) => (
          <label key={k}>
            <input type="checkbox" name={k} /> {v}
          </label>
        ))}
        <button>Sprawdź zakres bez pobierania</button>
      </form>
      {plan && (
        <article>
          <p>
            {plan.jobs.length} zadań · szacunek przed cache i ponowieniami{" "}
            {plan.estimated_requests} zapytań · limit prób{" "}
            {String(plan.scope.budget)} łącznie · cykle{" "}
            {String(plan.scope.cycles)} · przerwa{" "}
            {String(plan.scope.interval_hours)} h
          </p>
          <small>{plan.jobs.map((j) => j[1]).join(", ")}</small>
          {Object.entries(plan.limits.providers).map(([name, v]) => (
            <small key={name}>
              {name} · dziś {v.day.calls} /{" "}
              {v.limits.DAY ?? "brak limitu lokalnego"}
            </small>
          ))}
          <small>
            Żądania mogą zużywać płatne limity dostawców. Zero wyklucza nowe
            wywołania sieciowe.
          </small>
          <button
            className="primary"
            onClick={() =>
              run(async () => {
                await api("live/factory/start", {
                  ...plan.scope,
                  approved: true,
                  digest: plan.digest,
                });
                preview(undefined);
                await refresh();
              })
            }
          >
            Zatwierdź zakres i uruchom
          </button>
        </article>
      )}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          const d = new FormData(e.currentTarget);
          const at = String(d.get("cutoff"));
          run(async () =>
            show(
              await api(
                "live/factory/cards?q=" +
                  encodeURIComponent(String(d.get("query"))) +
                  (at
                    ? "&at=" + encodeURIComponent(new Date(at).toISOString())
                    : ""),
              ),
            ),
          );
        }}
      >
        <label>
          Wyszukaj w kartach
          <input name="query" required />
        </label>
        <label>
          Stan wiedzy na dzień i godzinę lokalną
          <input name="cutoff" type="datetime-local" />
        </label>
        <button>Szukaj kart</button>
      </form>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          const d = new FormData(e.currentTarget);
          const params = new URLSearchParams();
          d.forEach((v, k) => {
            if (v)
              params.set(
                k,
                k === "at" ? new Date(String(v)).toISOString() : String(v),
              );
          });
          run(async () => found(await api("live/factory/findings?" + params)));
        }}
      >
        <h2>Wyniki badań</h2>
        <label>
          Fraza lub źródło
          <input name="q" maxLength={120} />
        </label>
        <label>
          Identyfikator aktywa
          <input name="asset" />
        </label>
        <label>
          Kategoria wydarzenia
          <input name="category" />
        </label>
        <label>
          Reżim rynkowy
          <input name="regime" />
        </label>
        <label>
          Minimalna jakość 0–1
          <input type="number" step="0.01" min="0" max="1" name="quality" />
        </label>
        <label>
          Stan na chwilę
          <input type="datetime-local" name="at" />
        </label>
        <button>Szukaj wyników badań</button>
      </form>
      {facts?.length === 0 && (
        <p>
          Brak zgodnych badań. Walidacja wymaga co najmniej 10 rozłącznych
          obserwacji w grupie.
        </p>
      )}
      {facts?.map((x) => (
        <article key={x.revision}>
          <b>
            {x.asset} / {x.benchmark} · {x.category}
          </b>
          <p>
            Horyzont {x.horizon} · n={x.sample} · mediana nadwyżki{" "}
            {(100 * x.median).toFixed(2)}%
          </p>
          <small>
            {x.stale ? "Archiwalne" : "Opis historyczny"} · jakość{" "}
            {x.quality.toFixed(2)} · {x.regime || "bez reżimu"} · {x.available}
          </small>
          <small>{x.sources.join(", ")} · nie jest prognozą</small>
        </article>
      ))}
      {hits?.length === 0 && <p>Brak zapisanej karty dla tego zakresu.</p>}
      {hits?.map((x) => (
        <article key={x.asset}>
          <b>
            {x.name} · {x.asset}
          </b>
          <small>
            {x.status} · {x.available}
          </small>
          {x.prices && (
            <p>
              {x.prices.start} – {x.prices.end} · {x.prices.count} cen · presja{" "}
              {x.prices.fear?.score ?? "—"} · {x.prices.issues.join(", ")}
            </p>
          )}
        </article>
      ))}
    </details>
  );
}
