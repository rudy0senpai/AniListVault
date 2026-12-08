window.addEventListener('error', function (event) {
  var message = event.message || 'unknown error';
  var where = event.filename ? ' @ ' + event.filename + ':' + event.lineno : '';
  var el = document.createElement('div');
  el.id = '__animevault_js_error__';
  el.textContent = 'JS ERROR: ' + message + where;
  el.style.cssText = 'position:fixed;left:8px;right:8px;bottom:8px;z-index:2147483647;background:#b00020;color:#fff;padding:10px 14px;border-radius:8px;font:12px/1.4 monospace;white-space:pre-wrap;max-height:40vh;overflow:auto';
  document.body.appendChild(el);
  window.__animevaultJsError = message + where;
});