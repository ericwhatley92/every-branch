// Print buttons (inline handlers aren't allowed by the Content Security Policy).
document.querySelectorAll("[data-print]").forEach(function (button) {
  button.addEventListener("click", function () { window.print(); });
});
