window.QWebChannel = function (transport, cb) { this.objects = { bridge: window.__AV_BRIDGE__ }; setTimeout(() => cb(this), 0); };
window.qt = window.qt || { webChannelTransport: {} };
