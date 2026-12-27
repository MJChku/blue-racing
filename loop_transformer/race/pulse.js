// Ticks from a worker: a hidden tab slows its own timers down to one a second or fewer, and a practice race stops after 3 s without a request.
setInterval(()=>postMessage(0),50)
