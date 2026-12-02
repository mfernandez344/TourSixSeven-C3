document.addEventListener("DOMContentLoaded", function () {
  // Respaldo de imágenes externas si no hay conexión o la URL falla
  const images = document.querySelectorAll("img[data-fallback-src]");
  images.forEach(function (img) {
    img.addEventListener("error", function () {
      const fallback = img.getAttribute("data-fallback-src");
      if (fallback && img.getAttribute("src") !== fallback) {
        img.setAttribute("src", fallback);
      }
    });
  });

  // Cálculo dinámico referencial del costo total en la vista de detalle
  const reservaForm = document.getElementById("form-reserva");
  if (reservaForm) {
    const precioUnitario = Number(reservaForm.getAttribute("data-precio-unitario") || 0);
    const inputCantidad = reservaForm.querySelector("input[name='cantidad_participantes']");
    const totalPreview = document.getElementById("total-estimado-valor");

    const actualizarTotal = function () {
      if (!inputCantidad || !totalPreview) {
        return;
      }
      const cantidad = Math.max(0, parseInt(inputCantidad.value || "0", 10) || 0);
      const total = cantidad * precioUnitario;
      totalPreview.textContent = "$" + total.toLocaleString("es-CL") + " CLP";
    };

    if (inputCantidad) {
      inputCantidad.addEventListener("input", actualizarTotal);
      actualizarTotal();
    }
  }

  // Confirmación amigable antes de cancelar una reserva activa
  const cancelForms = document.querySelectorAll("form.js-confirm-cancel");
  cancelForms.forEach(function (form) {
    form.addEventListener("submit", function (event) {
      const ok = window.confirm(
        "¿Estás seguro de cancelar esta reserva? Los cupos se liberarán de inmediato."
      );
      if (!ok) {
        event.preventDefault();
      }
    });
  });
});
