// Attach confirm handlers to forms with data-confirm.
// External JS so the strict CSP (script-src 'self', no 'unsafe-inline') allows it.
(function () {
    "use strict";
    document.addEventListener("submit", function (ev) {
        var form = ev.target;
        if (form && form.dataset && form.dataset.confirm) {
            if (!window.confirm(form.dataset.confirm)) {
                ev.preventDefault();
            }
        }
    });
})();
