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
  if ([502, 503, 504].includes(res.status))
    window.dispatchEvent(
      new CustomEvent("clarity-update", {
        detail: [
          {
            id:
              "data-" +
              path.split("/")[0] +
              "-" +
              new Date().toISOString().slice(0, 10),
            text: "Nie udało się odświeżyć danych. Sprawdź Centrum integracji.",
            priority: 1,
          },
        ],
      }),
    );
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

// Called exclusively after an explicit opt-in by a trusted deployment.
// The caller stores the subscription at its own authenticated delivery service.
export async function connectPush(publicKey, register) {
  if (
    !("serviceWorker" in navigator) ||
    !("PushManager" in window) ||
    !("Notification" in window)
  )
    throw Error("Web Push niedostępny");
  if (!publicKey || typeof register !== "function")
    throw Error("Brak konfiguracji Web Push");
  if ((await Notification.requestPermission()) !== "granted") return false;
  const worker = await navigator.serviceWorker.ready;
  const subscription =
    (await worker.pushManager.getSubscription()) ||
    (await worker.pushManager.subscribe({
      userVisibleOnly: true,
      applicationServerKey: publicKey,
    }));
  await register(subscription.toJSON());
  return true;
}
