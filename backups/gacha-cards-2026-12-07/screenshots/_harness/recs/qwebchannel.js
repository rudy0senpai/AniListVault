window.QWebChannel = function (transport, cb) { this.objects = { recs: window.__RECS__ }; setTimeout(() => cb(this), 0); };
window.qt = window.qt || { webChannelTransport: {} };
