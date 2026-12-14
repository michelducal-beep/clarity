// Credentials stay in memory and requests never follow redirects.
export let token = "";
export async function api(path, body) {
  const res = await fetch("/" + path, {
    method: body ? "POST" : "GET",
    headers: {
      Authorization: "Bearer " + token,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body),
    redirect: "error",
    cache: "no-store",
    signal: AbortSignal.timeout(125000),
  });
  if (!res.ok)
    throw Error(
      {
        401: "Wprowadź token serwera w sekcji ⓘ Integracje.",
        409: "Konflikt z istniejącymi danymi.",
        413: "Plik lub żądanie jest zbyt duże.",
        429: "Osiągnięto limit. Spróbuj ponownie za minutę.",
        502: "Odpowiedź nie przeszła walidacji.",
        404: "Ta funkcja wymaga lokalnego API Clarity.",
        422: "Sprawdź instrumenty i zakres danych.",
        503: "Usługa niedostępna. Sprawdź konfigurację dostawcy.",
      }[res.status] || "Nie udało się pobrać danych.",
    );
  return res.json();
}
export function authenticate(value) {
  token = value;
}
