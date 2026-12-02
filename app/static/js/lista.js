// Confirmación antes de suprimir un caso (la autorización real la hace el servidor).
(function () {
  "use strict";
  document.querySelectorAll("form[data-confirmar]").forEach(function (form) {
    form.addEventListener("submit", function (evento) {
      if (!window.confirm(form.getAttribute("data-confirmar"))) { evento.preventDefault(); }
    });
  });
})();
