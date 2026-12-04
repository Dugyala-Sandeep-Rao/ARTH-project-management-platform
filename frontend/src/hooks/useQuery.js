import { useCallback, useEffect, useState } from "react";

/**
 * Minimal data-fetching hook.
 *
 * `fetcher` must be memoised (useCallback); whenever it changes the data is
 * re-fetched. Responses that arrive after a newer request started are ignored,
 * so fast typing in a search box can never show out-of-order results.
 * `loading` is derived (not stored), and the previous data stays visible while
 * a refresh is in flight.
 */
export function useQuery(fetcher) {
  const [nonce, setNonce] = useState(0);
  const [result, setResult] = useState({ fetcher: null, nonce: -1, data: undefined, error: null });

  useEffect(() => {
    let cancelled = false;
    fetcher()
      .then((data) => !cancelled && setResult({ fetcher, nonce, data, error: null }))
      .catch((error) => !cancelled && setResult((r) => ({ fetcher, nonce, data: r.data, error })));
    return () => {
      cancelled = true;
    };
  }, [fetcher, nonce]);

  const reload = useCallback(() => setNonce((n) => n + 1), []);
  const setData = useCallback((updater) => {
    setResult((r) => ({ ...r, data: typeof updater === "function" ? updater(r.data) : updater }));
  }, []);

  const loading = result.fetcher !== fetcher || result.nonce !== nonce;
  return { data: result.data, error: loading ? null : result.error, loading, reload, setData };
}
