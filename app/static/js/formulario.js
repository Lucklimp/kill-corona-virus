// Validación de apoyo en el navegador: mejora la experiencia del usuario,
// pero NO reemplaza la validación del servidor (que es la autoridad).
(function () {
  "use strict";
  var form = document.getElementById("form-caso");
  if (!form) { return; }

  // Rechaza campos que solo contienen espacios.
  form.querySelectorAll("[data-sin-espacios]").forEach(function (campo) {
    campo.addEventListener("input", function () {
      var vacio = campo.value.length > 0 && campo.value.trim().length === 0;
      campo.setCustomValidity(vacio ? "El campo no puede contener solo espacios." : "");
    });
  });

  // Contador de caracteres para observaciones.
  var obs = form.querySelector("[data-contador]");
  var contador = document.getElementById("contador-observaciones");
  if (obs && contador) {
    var actualizar = function () { contador.textContent = obs.value.length; };
    obs.addEventListener("input", actualizar);
    actualizar();
  }
})();
