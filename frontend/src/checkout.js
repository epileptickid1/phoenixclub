// Keep a key across network retries/reloads without storing customer details.
export async function checkoutKey(payload, create = true) {
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(JSON.stringify(payload)));
  const fingerprint = Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, '0')).join('');
  let previous;
  try { previous = JSON.parse(sessionStorage.getItem('checkout_attempt')); } catch { /* New attempt. */ }
  if (previous?.fingerprint === fingerprint && previous.key) return previous.key;
  if (!create) return null;
  const key = crypto.randomUUID();
  sessionStorage.setItem('checkout_attempt', JSON.stringify({ fingerprint, key }));
  return key;
}
