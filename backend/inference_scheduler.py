"""One inference slot per event loop, interactive priority and bounded aging."""
import asyncio
from contextlib import asynccontextmanager
from itertools import count


class InferenceScheduler:
    def __init__(self):
        self._active=False
        self._pending=[]
        self._sequence=count()
        self._changed=asyncio.Condition()

    def _next(self):
        now=asyncio.get_running_loop().time()
        # Each 15 s reduces the effective priority. A queued background job
        # eventually outranks new chat; no running inference is interrupted.
        return min(self._pending, key=lambda x:(x[0]-int((now-x[1])/15),x[2]))

    @asynccontextmanager
    async def slot(self, priority=0, queue_timeout=90):
        ticket=(priority,asyncio.get_running_loop().time(),next(self._sequence))
        acquired=False
        async with self._changed:
            self._pending.append(ticket)
            try:
                async with asyncio.timeout(queue_timeout):
                    await self._changed.wait_for(lambda: not self._active and self._next()==ticket)
                self._active=acquired=True
            finally:
                self._pending.remove(ticket)
                self._changed.notify_all()
        try:
            yield
        finally:
            if acquired:
                async with self._changed:
                    self._active=False
                    self._changed.notify_all()
