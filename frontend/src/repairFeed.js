import { customerApi } from './account';

const subscription = 'subscription Watch($id:Int!, $after:Int!){repairUpdates(repairId:$id,after:$after){id revision status}}';

// WebSocket is the normal UI transport. The two HTTP modes also run independently
// for the transport comparison or when a proxy cannot upgrade the connection.
export function followRepair(id, initialRevision, mode, onChange, onUnavailable) {
  const controller = new AbortController();
  let revision = initialRevision, displayed = initialRevision, refreshing = false;
  let socket, heartbeat, timer, retry;
  function unavailable(error) {
    if (![401, 403, 404].includes(error.response?.status)) return false;
    if (!controller.signal.aborted) onUnavailable?.(error);
    stop();
    return true;
  }
  async function refresh() {
    if (refreshing || controller.signal.aborted) return;
    refreshing = true;
    try {
      while (!controller.signal.aborted && displayed < revision) {
        const target = revision;
        await onChange(controller.signal);
        displayed = target;
      }
    } catch (error) {
      if (!controller.signal.aborted && !unavailable(error)) retry = setTimeout(refresh, 3000);
    } finally { refreshing = false; }
  }
  function update(state) {
    if (!controller.signal.aborted && state?.id === id && state.revision > revision) {
      revision = state.revision;
      clearTimeout(retry);
      refresh();
    }
  }
  async function poll(long, delay = 500) {
    if (controller.signal.aborted) return;
    try {
      const result = await customerApi.get(`/account/repairs/${id}/updates`, {
        params: { after: revision, wait: long ? 18 : 0 }, signal: controller.signal,
      });
      if (result.status === 200) { update(result.data); delay = 500; }
      else delay = Math.min(4000, delay * 2);
      if (!controller.signal.aborted) timer = setTimeout(() => poll(long, delay), long ? 0 : delay);
    } catch (error) {
      if (controller.signal.aborted || unavailable(error)) return;
      timer = setTimeout(() => poll(long), 4000);
    }
  }
  if (mode === 'adaptive' || mode === 'long') poll(mode === 'long');
  else {
    const address = new URL('/api/account/repair-feed', location.href);
    address.protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
    socket = new WebSocket(address, 'graphql-transport-ws');
    const send = msg => socket.send(JSON.stringify(msg));
    socket.onopen = () => {
      send({ type: 'connection_init' });
      heartbeat = setInterval(() => { if (socket.readyState === WebSocket.OPEN) send({ type: 'ping' }); }, 25000);
    };
    socket.onmessage = event => {
      const msg = JSON.parse(event.data);
      if (msg.type === 'connection_ack') send({ id: 'status', type: 'subscribe',
        payload: { query: subscription, variables: { id, after: revision } } });
      else if (msg.type === 'ping') send({ type: 'pong' });
      else if (msg.type === 'next' && msg.payload.errors?.length) socket.close();
      else if (msg.type === 'next') update(msg.payload.data?.repairUpdates);
      else if (msg.type === 'error' || msg.type === 'complete') socket.close();
    };
    socket.onclose = () => { clearInterval(heartbeat); if (!controller.signal.aborted) poll(true); };
  }
  function stop() { controller.abort(); clearTimeout(timer); clearTimeout(retry); clearInterval(heartbeat); socket?.close(); }
  return stop;
}
