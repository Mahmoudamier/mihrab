/* QWebChannel bridge: one JSON request slot plus pushed events. */
(function () {
  const M = (window.Mihrab = window.Mihrab || {});
  M.api = null;
  M.channelReady = new Promise((resolve, reject) => {
    M._resolveChannel = resolve;
    M._rejectChannel = reject;
  });
  M.events = [];
  M.onEvent = null;

  M.request = function (method, args) {
    return M.channelReady.then(
      () =>
        new Promise((resolve, reject) => {
          const payload = JSON.stringify({ method, args: args || {} });
          let settled = false;
          const slow = ['adhan_import', 'backup_export', 'backup_pick', 'backup_restore', 'reset_data', 'open_data_folder'];
          const timeout = setTimeout(() => {
            if (settled) return;
            settled = true;
            reject(new Error(M.t('err.timeout')));
          }, slow.indexOf(method) >= 0 ? 180000 : 30000);
          try {
            M.api.request(payload, (raw) => {
              if (settled) return;
              settled = true;
              clearTimeout(timeout);
              let parsed;
              try {
                parsed = JSON.parse(raw);
              } catch (e) {
                reject(new Error(M.t('err.generic')));
                return;
              }
              if (!parsed || parsed.ok === false) {
                reject(new Error((parsed && parsed.error) || M.t('err.generic')));
                return;
              }
              resolve(parsed.data);
            });
          } catch (e) {
            clearTimeout(timeout);
            if (!settled) {
              settled = true;
              reject(e);
            }
          }
        })
    );
  };

  M.initChannel = function () {
    if (typeof QWebChannel === 'undefined' || typeof qt === 'undefined' || !qt.webChannelTransport) {
      M._rejectChannel(new Error(M.t('err.noChannel')));
      return M.channelReady;
    }
    try {
      new QWebChannel(qt.webChannelTransport, (channel) => {
        M.api = channel.objects.api;
        if (!M.api) {
          M._rejectChannel(new Error(M.t('err.noChannel')));
          return;
        }
        try {
          M.api.event.connect((name, payload) => {
            let data = {};
            try { data = JSON.parse(payload || '{}'); } catch (e) { data = {}; }
            if (typeof M.onEvent === 'function') M.onEvent(name, data);
            M.events.forEach((fn) => {
              try { fn(name, data); } catch (e) { console.error(e); }
            });
          });
        } catch (e) {
          console.error('event connect failed', e);
        }
        M._resolveChannel(M.api);
      });
    } catch (e) {
      M._rejectChannel(e);
    }
    return M.channelReady;
  };
})();
